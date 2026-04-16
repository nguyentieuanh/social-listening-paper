"""
Standalone trend explorer — fetches directly from HF Daily Papers API,
no DB or LLM needed. Used to validate that crawled data matches real tech news.

Usage:
  python explore_trends.py
"""

import math
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import NamedTuple

from huggingface_hub import HfApi

# ── keyword taxonomy for quick topic grouping ──────────────────────────────
TOPIC_KEYWORDS: dict[str, list[str]] = {
    "LLM Reasoning": ["reasoning", "chain-of-thought", "cot", "thinking", "o1", "r1", "grpo", "rlvr", "math", "logic"],
    "Vision-Language Models": ["vision", "vla", "vlm", "multimodal", "image", "video", "visual", "clip", "vit"],
    "Reinforcement Learning": ["reinforcement", "rlhf", "rl ", " rl,", "reward", "policy", "dpo", "ppo", "grpo"],
    "Efficient / Small Models": ["efficient", "distill", "quantiz", "pruning", "lora", "adapter", "small model", "mobile", "edge"],
    "Code Generation": ["code", "programming", "software", "copilot", "coding", "devin", "swe"],
    "Agents & Tool Use": ["agent", "tool use", "function call", "agentic", "autonomous", "planning", "action"],
    "Diffusion / Image Gen": ["diffusion", "stable diffusion", "image gen", "text-to-image", "flux", "dit", "sora"],
    "RAG / Knowledge": ["retrieval", "rag", "knowledge", "grounding", "hallucin", "fact"],
    "Safety / Alignment": ["safety", "alignment", "harmless", "jailbreak", "red team", "bias", "guardrail"],
    "Mixture of Experts": ["moe", "mixture of expert", "sparse"],
    "3D / Robotics": ["3d", "robot", "embodied", "navigation", "manipulation", "nerf", "gaussian splatting"],
    "Audio / Speech": ["audio", "speech", "voice", "tts", "asr", "whisper"],
    "Long Context": ["long context", "context length", "long-range", "128k", "1m token"],
    "Medical / Science AI": ["medical", "biology", "protein", "drug", "clinical", "genomic"],
    "Scaling / Architecture": ["scaling", "transformer", "attention", "mamba", "ssm", "architecture"],
}


class Paper(NamedTuple):
    paper_id: str
    title: str
    abstract: str
    upvotes: int
    published_at: str
    authors: list[str]


def fetch_day(date_str: str) -> list[Paper]:
    api = HfApi()
    try:
        raw = list(api.list_daily_papers(date=date_str))
        return [
            Paper(
                paper_id=p.id,
                title=p.title or "",
                abstract=(p.summary or "")[:600],
                upvotes=p.upvotes or 0,
                published_at=str(p.published_at)[:10] if p.published_at else date_str,
                authors=[a.name for a in (p.authors or [])[:3]],
            )
            for p in raw
        ]
    except Exception as e:
        print(f"  [!] {date_str}: {e}")
        return []


def classify_topics(paper: Paper) -> list[str]:
    text = (paper.title + " " + paper.abstract).lower()
    return [
        topic
        for topic, kws in TOPIC_KEYWORDS.items()
        if any(kw in text for kw in kws)
    ] or ["Other"]


def upvote_score(upvotes: int) -> float:
    return math.log1p(upvotes)


def analyze_day(date_str: str, papers: list[Paper]) -> dict:
    if not papers:
        return {}

    topic_counts: Counter = Counter()
    topic_upvotes: dict[str, float] = defaultdict(float)
    top_papers = sorted(papers, key=lambda p: p.upvotes, reverse=True)

    for p in papers:
        topics = classify_topics(p)
        for t in topics:
            topic_counts[t] += 1
            topic_upvotes[t] += upvote_score(p.upvotes)

    # Weighted rank: count * avg_upvote_score
    topic_score = {
        t: topic_counts[t] * (topic_upvotes[t] / topic_counts[t])
        for t in topic_counts
    }

    return {
        "date": date_str,
        "total_papers": len(papers),
        "median_upvotes": sorted([p.upvotes for p in papers])[len(papers) // 2],
        "top_topics": sorted(topic_score.items(), key=lambda x: x[1], reverse=True)[:6],
        "top_papers": top_papers[:5],
    }


def print_day_report(report: dict) -> None:
    if not report:
        return
    d = report["date"]
    print(f"\n{'═'*70}")
    print(f"  {d}  |  {report['total_papers']} papers  |  median upvotes: {report['median_upvotes']}")
    print(f"{'═'*70}")

    print("\n  TOP TOPICS (by volume × avg upvote-score):")
    for i, (topic, score) in enumerate(report["top_topics"], 1):
        bar = "█" * min(int(score * 2), 30)
        print(f"  {i}. {topic:<30} {bar} ({score:.1f})")

    print("\n  TOP 5 PAPERS BY UPVOTES:")
    for p in report["top_papers"]:
        topics = classify_topics(p)
        print(f"  [{p.upvotes:>4}▲] {p.title[:65]}")
        print(f"         topics: {', '.join(topics[:3])}")
        print(f"         https://huggingface.co/papers/{p.paper_id}")


# ── DATES TO EXPLORE ────────────────────────────────────────────────────────
# Mix of:
# - Known tech news moments (DeepSeek R1, GPT-4o, Llama 3/4, Gemini 2.0...)
# - Recent days
DATES_TO_CHECK = [
    # 2025 — known inflection points
    "2025-01-21",   # DeepSeek R1 open-source announcement (Jan 20)
    "2025-01-27",   # DeepSeek-R1 full open-source release + viral moment
    "2025-02-19",   # Grok 3 announcement + reasoning model surge
    "2025-04-07",   # Week of Llama 4 Scout/Maverick release (Apr 5)
    "2025-07-14",   # Mid-year: VLA/embodied AI surge per Paper Espresso
    # 2026 — recent
    "2026-02-10",
    "2026-03-18",
    "2026-04-10",
    "2026-04-14",
    "2026-04-16",   # today
]


def main() -> None:
    print("\nHF Paper Trend Explorer — cross-checking with tech news")
    print("Fetching papers from HuggingFace Daily Papers API...\n")

    daily_reports = []
    for d in DATES_TO_CHECK:
        print(f"  Fetching {d}...", end=" ", flush=True)
        papers = fetch_day(d)
        print(f"{len(papers)} papers")
        report = analyze_day(d, papers)
        if report:
            daily_reports.append(report)

    # ── Per-day reports ─────────────────────────────────────────────────────
    for report in daily_reports:
        print_day_report(report)

    # ── Aggregate trend across all fetched days ──────────────────────────────
    print(f"\n\n{'═'*70}")
    print("  AGGREGATE TOPIC TREND across all fetched days")
    print(f"{'═'*70}")
    agg: Counter = Counter()
    for r in daily_reports:
        for topic, score in r["top_topics"]:
            agg[topic] += score
    for i, (topic, score) in enumerate(agg.most_common(10), 1):
        bar = "█" * min(int(score / 5), 40)
        print(f"  {i:>2}. {topic:<32} {bar} ({score:.0f})")

    # ── Top papers overall ────────────────────────────────────────────────────
    all_papers = [p for r in daily_reports for p in r["top_papers"]]
    dedup = {p.paper_id: p for p in all_papers}
    top_overall = sorted(dedup.values(), key=lambda p: p.upvotes, reverse=True)[:10]

    print(f"\n\n{'═'*70}")
    print("  TOP 10 PAPERS OVERALL (across all sampled days)")
    print(f"{'═'*70}")
    for p in top_overall:
        topics = classify_topics(p)
        print(f"\n  [{p.upvotes:>5}▲] {p.title}")
        print(f"          date:   {p.published_at}")
        print(f"          topics: {', '.join(topics[:3])}")
        print(f"          url:    https://huggingface.co/papers/{p.paper_id}")


if __name__ == "__main__":
    main()
