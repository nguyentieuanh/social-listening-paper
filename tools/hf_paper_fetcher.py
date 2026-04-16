from datetime import date, timedelta
from typing import Literal

import structlog
from huggingface_hub import HfApi
from pydantic import BaseModel, Field

from tools.base import BaseTool

logger = structlog.get_logger()

# HF API hard cap — requests with limit > this return 400 Bad Request.
_HF_MAX_LIMIT = 100
# Max papers to collect when paginating day-by-day (weekly/monthly).
_PAGINATE_CAP = {"weekly": 350, "monthly": 600}


class HfFetchArgs(BaseModel):
    granularity: Literal["daily", "weekly", "monthly"]
    date_ref: str
    sort: str = Field("publishedAt", pattern="^(publishedAt|trending)$")
    limit: int = Field(50, ge=1, le=200)


class HfFetchResult(BaseModel):
    papers: list[dict]
    total_count: int
    date_ref: str
    granularity: str


class HfPaperFetcherTool(BaseTool):
    name = "hf_paper_fetcher"
    timeout_seconds = 120   # pagination fetches multiple days — needs longer timeout

    # ── date helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _days_in_range(granularity: str, date_ref: str) -> list[date]:
        """Return list of dates to iterate for weekly/monthly pagination."""
        today = date.today()
        if granularity == "weekly":
            # Parse YYYY-Www → Monday of that week
            year, week_str = date_ref.split("-W")
            monday = date.fromisocalendar(int(year), int(week_str), 1)
            days = [monday + timedelta(days=i) for i in range(7)]
        elif granularity == "monthly":
            # Parse YYYY-MM → all days of the month up to today
            year, month = int(date_ref[:4]), int(date_ref[5:7])
            d = date(year, month, 1)
            days = []
            while d.month == month and d <= today:
                days.append(d)
                d += timedelta(days=1)
        else:
            return []
        # Exclude future dates
        return [d for d in days if d <= today]

    # ── core fetch ────────────────────────────────────────────────────────────

    def _fetch_day(self, api: HfApi, day: date, sort: str, limit: int) -> list[dict]:
        """Fetch papers for a single day (limit capped at HF max)."""
        capped = min(limit, _HF_MAX_LIMIT)
        try:
            papers = api.list_daily_papers(date=str(day), sort=sort, limit=capped)
            return [self._normalize(p) for p in papers]
        except Exception as exc:
            logger.warning("hf_fetch.day_error", day=str(day), error=str(exc)[:100])
            return []

    async def _execute(self, args: HfFetchArgs) -> HfFetchResult:
        api = HfApi()

        if args.granularity == "daily":
            day = date.fromisoformat(args.date_ref[:10])
            paper_list = self._fetch_day(api, day, args.sort, args.limit)

        else:
            # weekly / monthly: paginate day-by-day and deduplicate by paper id
            days = self._days_in_range(args.granularity, args.date_ref)
            cap = _PAGINATE_CAP[args.granularity]
            seen: set[str] = set()
            paper_list: list[dict] = []

            for day in days:
                if len(paper_list) >= cap:
                    break
                daily = self._fetch_day(api, day, args.sort, limit=_HF_MAX_LIMIT)
                for p in daily:
                    if p["id"] not in seen:
                        seen.add(p["id"])
                        paper_list.append(p)

            logger.info(
                "hf_fetch.paginated",
                granularity=args.granularity,
                date_ref=args.date_ref,
                days_fetched=len(days),
                total=len(paper_list),
            )

        logger.info(
            "hf_fetch.complete",
            granularity=args.granularity,
            date_ref=args.date_ref,
            count=len(paper_list),
        )
        return HfFetchResult(
            papers=paper_list,
            total_count=len(paper_list),
            date_ref=args.date_ref,
            granularity=args.granularity,
        )

    def _normalize(self, paper) -> dict:
        """Normalize HfApi Paper object → dict with consistent schema."""
        return {
            "id": paper.id,
            "title": paper.title,
            "authors": [a.name for a in (paper.authors or [])],
            "abstract": (paper.summary or "")[:2000],
            "upvotes": paper.upvotes or 0,
            "publishedAt": str(paper.published_at)[:10] if paper.published_at else "",
            "pdf_url": f"https://arxiv.org/pdf/{paper.id}",
        }
