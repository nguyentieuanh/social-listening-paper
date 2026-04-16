"""
GitHub Trending Fetcher — tìm repo AI/ML nổi bật theo granularity.

Nguồn dữ liệu: GitHub Search API + GraphQL (star history).

Signals tương tự HF Papers:
- stars       ↔ upvotes
- star_velocity (stars/day) ↔ tốc độ tăng upvotes
- topics/tags ↔ paper topics
- created_at  ↔ published_at

Granularity mapping:
- daily   → repos created trong 1 ngày, sorted by stars
- weekly  → repos created trong 7 ngày, sorted by stars
- monthly → repos created trong 30 ngày, sorted by stars

Rate limits (với token):
- Search: 30 req/min
- REST Core: 5000 req/h
- GraphQL: 5000 req/h
"""

import asyncio
import math
from datetime import date, datetime, timedelta
from typing import Literal

import structlog
from pydantic import BaseModel, Field

from core.schemas import RepoSignal
from tools.base import BaseTool, ToolError

logger = structlog.get_logger()

# Topics AI/ML để search — dùng OR query
_AI_TOPICS = [
    "llm",
    "large-language-models",
    "machine-learning",
    "deep-learning",
    "generative-ai",
    "transformer",
    "diffusion-model",
    "reinforcement-learning",
    "computer-vision",
    "nlp",
]

# Số topics search song song (mỗi topic 1 request)
_TOPICS_TO_FETCH = 5


class GithubFetchArgs(BaseModel):
    granularity: Literal["daily", "weekly", "monthly"]
    date_ref: str       # ISO date (YYYY-MM-DD), week (YYYY-WNN), month (YYYY-MM)
    limit: int = Field(30, ge=1, le=100)
    min_stars: int = Field(3, ge=0)   # lọc bỏ repo rác
    github_token: str = ""            # override settings token if provided


class GithubFetchResult(BaseModel):
    repos: list[RepoSignal]
    total_count: int
    date_ref: str
    granularity: str
    topics_searched: list[str]


class GithubTrendingFetcherTool(BaseTool):
    name = "github_trending_fetcher"
    timeout_seconds = 45  # search nhiều topics song song

    async def _execute(self, args: GithubFetchArgs) -> GithubFetchResult:
        from core.config import get_settings
        settings = get_settings()

        token = args.github_token or settings.github_token
        if not token:
            raise ToolError("NO_TOKEN", retryable=False, message="GITHUB_TOKEN not set")

        since_date = _resolve_since_date(args.granularity, args.date_ref)
        since_str = since_date.strftime("%Y-%m-%d")

        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        # Fetch từ nhiều topics song song
        topics = _AI_TOPICS[:_TOPICS_TO_FETCH]
        tasks = [
            _search_repos(topic, since_str, args.min_stars, headers)
            for topic in topics
        ]
        results_per_topic = await asyncio.gather(*tasks, return_exceptions=True)

        # Dedup bằng repo full_name
        seen: set[str] = set()
        all_raw: list[dict] = []
        for result in results_per_topic:
            if isinstance(result, Exception):
                logger.warning("github.search_failed", error=str(result)[:120])
                continue
            for r in result:
                if r["full_name"] not in seen:
                    seen.add(r["full_name"])
                    all_raw.append(r)

        # Sort by stars desc, take top N
        all_raw.sort(key=lambda r: r["stargazers_count"], reverse=True)
        top_raw = all_raw[: args.limit]

        # Fetch README for top 15 repos in parallel (rest not worth extra API calls)
        readme_tasks = [
            _fetch_readme(r["full_name"], headers)
            for r in top_raw[:15]
        ]
        readmes_raw = await asyncio.gather(*readme_tasks, return_exceptions=True)
        readme_map: dict[str, str] = {}
        for raw_repo, readme in zip(top_raw[:15], readmes_raw):
            if isinstance(readme, str):
                readme_map[raw_repo["full_name"]] = readme

        repos = [_normalize(r, readme_map.get(r["full_name"], "")) for r in top_raw]

        logger.info(
            "github.fetch_done",
            granularity=args.granularity,
            date_ref=args.date_ref,
            repos=len(repos),
            total_deduped=len(all_raw),
        )

        return GithubFetchResult(
            repos=repos,
            total_count=len(repos),
            date_ref=args.date_ref,
            granularity=args.granularity,
            topics_searched=topics,
        )


# ─── Helpers ────────────────────────────────────────────────────────────────


def _resolve_since_date(granularity: str, date_ref: str) -> date:
    """
    Map granularity → lookback window để tìm repos đang trending.
    "Trending" = repos tạo gần đây + đang được star nhiều (star_velocity cao).
    Dùng window rộng hơn để có đủ data, sau đó sort theo stars + velocity.

    daily   → tạo trong 14 ngày gần nhất
    weekly  → tạo trong 30 ngày gần nhất
    monthly → tạo trong 90 ngày gần nhất
    """
    try:
        anchor = date.fromisoformat(date_ref[:10])
    except ValueError:
        anchor = date.today()

    windows = {"daily": 14, "weekly": 30, "monthly": 90}
    days = windows.get(granularity, 14)
    return anchor - timedelta(days=days)


async def _fetch_readme(full_name: str, headers: dict) -> str:
    """Fetch raw README content. Returns empty string on any failure."""
    import httpx

    raw_headers = {**headers, "Accept": "application/vnd.github.raw+json"}
    url = f"https://api.github.com/repos/{full_name}/readme"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url, headers=raw_headers)
            if resp.status_code == 200:
                text = resp.text
                # Strip markdown noise: badges, HTML tags, excessive whitespace
                import re
                text = re.sub(r"!\[.*?\]\(.*?\)", "", text)        # images
                text = re.sub(r"\[!\[.*?\]\(.*?\)\]\(.*?\)", "", text)  # badge links
                text = re.sub(r"<[^>]+>", "", text)                # HTML tags
                text = re.sub(r"\n{3,}", "\n\n", text)             # blank lines
                return text[:2500].strip()
    except Exception:
        pass
    return ""


async def _search_repos(topic: str, since_str: str, min_stars: int, headers: dict) -> list[dict]:
    """Search GitHub repos by topic, created after since_str."""
    import httpx

    query = f"topic:{topic} created:>{since_str} stars:>={min_stars}"
    url = "https://api.github.com/search/repositories"
    params = {
        "q": query,
        "sort": "stars",
        "order": "desc",
        "per_page": 20,
    }

    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(url, headers=headers, params=params)
        if resp.status_code == 403:
            raise ToolError("RATE_LIMITED", retryable=True, message="GitHub search rate limit")
        if resp.status_code != 200:
            raise ToolError("HTTP_ERROR", retryable=False, message=f"HTTP {resp.status_code}")
        data = resp.json()
        return data.get("items", [])


def _normalize(raw: dict, readme: str = "") -> RepoSignal:
    """GitHub API dict → RepoSignal."""
    created_at = datetime.fromisoformat(raw["created_at"].replace("Z", "+00:00")).date()
    pushed_at_str = raw.get("pushed_at") or raw["created_at"]
    pushed_at = datetime.fromisoformat(pushed_at_str.replace("Z", "+00:00")).date()

    stars = raw.get("stargazers_count", 0)
    age_days = max(1, (date.today() - created_at).days)
    star_velocity = round(stars / age_days, 2)

    # Extract keywords from description + README (README gives richer signal)
    desc = (raw.get("description") or "").lower()
    combined_text = f"{desc} {readme[:500].lower()}"
    keywords = _extract_keywords(combined_text)

    return RepoSignal(
        repo_id=raw["full_name"],
        name=raw["name"],
        description=(raw.get("description") or "")[:300],
        readme=readme,
        url=raw["html_url"],
        stars=stars,
        forks=raw.get("forks_count", 0),
        language=raw.get("language") or "",
        topics=raw.get("topics", []),
        keywords=keywords,
        created_at=created_at,
        pushed_at=pushed_at,
        star_velocity=star_velocity,
        upvote_score=round(math.log1p(stars), 4),
    )


# Technical keyword patterns common in AI repos
_TECH_KEYWORDS = {
    "llm", "rag", "agent", "finetune", "fine-tune", "lora", "qlora",
    "transformer", "diffusion", "vit", "bert", "gpt", "mistral", "llama",
    "gemma", "qwen", "deepseek", "embedding", "inference", "quantization",
    "rlhf", "dpo", "grpo", "multimodal", "vision", "speech", "retrieval",
    "benchmark", "evaluation", "prompt", "chain-of-thought", "reasoning",
    "moe", "mixture-of-experts", "context", "attention", "tokenizer",
}


def _extract_keywords(text: str) -> list[str]:
    """Extract known AI/ML keywords from description text."""
    words = set(text.replace("-", " ").split())
    found = [kw for kw in _TECH_KEYWORDS if kw.replace("-", " ") in text or kw in words]
    return found[:8]
