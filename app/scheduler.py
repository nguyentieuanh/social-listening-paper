"""
Background scheduler — chạy cùng FastAPI process.

3 khung giờ crawl tự động (UTC):
  - 02:00 UTC (09:00 ICT) — sáng: fetch papers hôm qua đã finalize
  - 09:00 UTC (16:00 ICT) — chiều: update papers mới trong ngày
  - 14:00 UTC (21:00 ICT) — tối: sweep cuối ngày trước midnight UTC

Mỗi slot: fetch HF daily (hôm nay + hôm qua) để đảm bảo không bỏ sót.
"""

from datetime import date, timedelta

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = structlog.get_logger()

_scheduler: AsyncIOScheduler | None = None


async def _run_daily_fetch(label: str) -> None:
    """Fetch HF papers cho hôm nay và hôm qua — đảm bảo không bỏ sót."""
    from app.cli import _fetch

    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    logger.info("scheduler.job_start", label=label, today=today, yesterday=yesterday)

    for date_ref in [today, yesterday]:
        try:
            await _fetch("daily", date_ref)
            logger.info("scheduler.fetch_ok", label=label, date_ref=date_ref)
        except Exception as exc:
            # Log và tiếp tục — không để một ngày fail block ngày còn lại
            logger.error("scheduler.fetch_error", label=label, date_ref=date_ref, error=str(exc)[:200])


async def _run_weekly_sweep() -> None:
    """Chạy mỗi thứ Hai — fetch weekly để có aggregated view."""
    from app.cli import _fetch

    today = date.today()
    iso = today.isocalendar()
    week_ref = f"{iso.year}-W{iso.week:02d}"
    try:
        await _fetch("weekly", week_ref)
        logger.info("scheduler.weekly_ok", week_ref=week_ref)
    except Exception as exc:
        logger.error("scheduler.weekly_error", week_ref=week_ref, error=str(exc)[:200])


async def _run_monthly_sweep() -> None:
    """Chạy ngày 1 mỗi tháng — fetch monthly + consolidate topics."""
    from app.cli import _consolidate, _fetch

    month_ref = date.today().strftime("%Y-%m")
    try:
        await _fetch("monthly", month_ref)
        logger.info("scheduler.monthly_fetch_ok", month_ref=month_ref)
    except Exception as exc:
        logger.error("scheduler.monthly_fetch_error", month_ref=month_ref, error=str(exc)[:200])

    try:
        await _consolidate(month_ref)
        logger.info("scheduler.monthly_consolidate_ok", month_ref=month_ref)
    except Exception as exc:
        logger.error("scheduler.monthly_consolidate_error", month_ref=month_ref, error=str(exc)[:200])


def start() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = AsyncIOScheduler(timezone="UTC")

    # ── Daily: 3 slots ────────────────────────────────────────────────────────
    _scheduler.add_job(
        _run_daily_fetch, CronTrigger(hour=2, minute=0),
        id="daily_morning", name="Daily fetch — morning (02:00 UTC / 09:00 ICT)",
        kwargs={"label": "morning"},
        max_instances=1, coalesce=True, misfire_grace_time=600,
    )
    _scheduler.add_job(
        _run_daily_fetch, CronTrigger(hour=9, minute=0),
        id="daily_afternoon", name="Daily fetch — afternoon (09:00 UTC / 16:00 ICT)",
        kwargs={"label": "afternoon"},
        max_instances=1, coalesce=True, misfire_grace_time=600,
    )
    _scheduler.add_job(
        _run_daily_fetch, CronTrigger(hour=14, minute=0),
        id="daily_evening", name="Daily fetch — evening (14:00 UTC / 21:00 ICT)",
        kwargs={"label": "evening"},
        max_instances=1, coalesce=True, misfire_grace_time=600,
    )

    # ── Weekly: thứ Hai 03:00 UTC ─────────────────────────────────────────────
    _scheduler.add_job(
        _run_weekly_sweep, CronTrigger(day_of_week="mon", hour=3, minute=0),
        id="weekly_sweep", name="Weekly fetch — Monday 03:00 UTC",
        max_instances=1, coalesce=True, misfire_grace_time=1800,
    )

    # ── Monthly: ngày 1 lúc 04:00 UTC ────────────────────────────────────────
    _scheduler.add_job(
        _run_monthly_sweep, CronTrigger(day=1, hour=4, minute=0),
        id="monthly_sweep", name="Monthly fetch + consolidate — 1st 04:00 UTC",
        max_instances=1, coalesce=True, misfire_grace_time=3600,
    )

    _scheduler.start()
    logger.info(
        "scheduler.started",
        jobs=[j.name for j in _scheduler.get_jobs()],
    )
    return _scheduler


def stop() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("scheduler.stopped")
    _scheduler = None
