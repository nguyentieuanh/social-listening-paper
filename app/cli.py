"""
CLI entrypoint for scheduled jobs.
Usage:
  python -m app.cli fetch --granularity daily
  python -m app.cli consolidate --month current
  python -m app.cli lifecycle --update
"""

import asyncio
import hashlib
import json
from datetime import date, datetime, timezone

import structlog

logger = structlog.get_logger()


def _content_hash(title: str, abstract: str) -> str:
    """
    Hash based only on immutable content (title + abstract).
    Does NOT include upvotes — upvotes change daily and are tracked
    separately in daily_paper_appearances (append-only log).
    """
    return hashlib.sha256(f"{title}{abstract}".encode()).hexdigest()[:64]


async def _fetch(granularity: str, date_ref: str) -> None:
    from db.engine import get_session_factory
    from db.repositories.daily_appearance_repo import DailyAppearanceRepository
    from db.repositories.fetch_job_repo import FetchJobRepository
    from db.repositories.paper_repo import PaperRepository
    from tools.hf_paper_fetcher import HfFetchArgs, HfPaperFetcherTool

    factory = get_session_factory()
    async with factory() as session:
        fetch_repo = FetchJobRepository(session)
        paper_repo = PaperRepository(session)
        appearance_repo = DailyAppearanceRepository(session)

        job = await fetch_repo.create_running(granularity, date_ref)

        try:
            tool = HfPaperFetcherTool()
            args = HfFetchArgs(granularity=granularity, date_ref=date_ref)
            result = await tool.run(args, trace_id=f"cli_{date_ref}")

            new_papers = 0
            updated_papers = 0
            new_appearances = 0

            for raw in result.papers:
                paper_id = raw["id"]
                title = raw["title"]
                abstract = raw["abstract"]
                upvotes = raw["upvotes"]
                c_hash = _content_hash(title, abstract)

                # 1. Upsert paper — immutable fields only set on first insert,
                #    upvotes always updated to latest.
                _, created = await paper_repo.upsert(
                    paper_id,
                    {
                        "title": title,
                        "authors": json.dumps(raw["authors"]),
                        "abstract_raw": abstract,
                        "abstract_sanitized": abstract,   # scorer will sanitize later
                        "upvotes": upvotes,
                        "upvote_score": 0.0,              # scorer will fill in
                        "novelty_score": 0.0,             # scorer will fill in
                        "published_at": date.fromisoformat(raw["publishedAt"][:10]),
                        "content_hash": c_hash,
                        "fetched_at": datetime.now(timezone.utc).replace(tzinfo=None),
                    },
                )
                if created:
                    new_papers += 1
                else:
                    updated_papers += 1

                # 2. Append-only appearance log — one row per (paper_id, date_ref, granularity).
                #    If already logged today (e.g. re-run), skip silently.
                _, appearance_created = await appearance_repo.insert_if_new(
                    paper_id=paper_id,
                    date_ref=date_ref,
                    granularity=granularity,
                    upvotes_snapshot=upvotes,
                )
                if appearance_created:
                    new_appearances += 1

            await fetch_repo.mark_completed(job, len(result.papers))
            await session.commit()
            logger.info(
                "cli.fetch_done",
                granularity=granularity,
                date_ref=date_ref,
                total=len(result.papers),
                new_papers=new_papers,
                updated_papers=updated_papers,
                new_appearances=new_appearances,
            )
        except Exception as exc:
            await fetch_repo.mark_failed(job, str(exc))
            await session.commit()
            logger.error("cli.fetch_failed", error=str(exc))
            raise


async def _consolidate(month: str) -> None:
    from agents.nodes.consolidator import consolidate_monthly_topics
    from db.engine import get_session_factory
    from db.repositories.topic_repo import TopicRepository

    if month == "current":
        month = date.today().strftime("%Y-%m")

    factory = get_session_factory()
    async with factory() as session:
        topic_repo = TopicRepository(session)
        fine_topics = await topic_repo.get_fine_topics(limit=200)
        pairs = [(t.label, t.paper_count) for t in fine_topics]
        result = await consolidate_monthly_topics(pairs)
        logger.info(
            "cli.consolidate_done",
            month=month,
            clusters=len(result.get("consolidated_topics", [])),
        )


async def _lifecycle_update() -> None:
    logger.info("cli.lifecycle_update_stub — implement when lifecycle_repo is wired")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")

    fetch_p = subparsers.add_parser("fetch")
    fetch_p.add_argument("--granularity", choices=["daily", "weekly", "monthly"], default="daily")
    fetch_p.add_argument("--date-ref", default=date.today().isoformat())

    consolidate_p = subparsers.add_parser("consolidate")
    consolidate_p.add_argument("--month", default="current")

    lifecycle_p = subparsers.add_parser("lifecycle")
    lifecycle_p.add_argument("--update", action="store_true")

    args = parser.parse_args()

    if args.command == "fetch":
        asyncio.run(_fetch(args.granularity, args.date_ref))
    elif args.command == "consolidate":
        asyncio.run(_consolidate(args.month))
    elif args.command == "lifecycle":
        asyncio.run(_lifecycle_update())
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
