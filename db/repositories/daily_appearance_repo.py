from datetime import datetime, timezone

import structlog
from sqlalchemy import select

from db.models.daily_appearance import DailyPaperAppearance
from db.repositories.base import BaseRepository

logger = structlog.get_logger()


class DailyAppearanceRepository(BaseRepository[DailyPaperAppearance]):
    model = DailyPaperAppearance

    async def insert_if_new(
        self,
        paper_id: str,
        date_ref: str,
        granularity: str,
        upvotes_snapshot: int,
    ) -> tuple[DailyPaperAppearance, bool]:
        """
        Insert a new appearance record. Returns (record, created=True/False).
        If the same (paper_id, date_ref, granularity) already exists, skip — never update.
        """
        stmt = select(DailyPaperAppearance).where(
            DailyPaperAppearance.paper_id == paper_id,
            DailyPaperAppearance.date_ref == date_ref,
            DailyPaperAppearance.granularity == granularity,
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            return existing, False

        record = DailyPaperAppearance(
            paper_id=paper_id,
            date_ref=date_ref,
            granularity=granularity,
            upvotes_snapshot=upvotes_snapshot,
            crawled_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        return await self.add(record), True

    async def get_upvote_history(self, paper_id: str) -> list[DailyPaperAppearance]:
        """Return all historical upvote snapshots for a paper, oldest first."""
        stmt = (
            select(DailyPaperAppearance)
            .where(DailyPaperAppearance.paper_id == paper_id)
            .order_by(DailyPaperAppearance.crawled_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_papers_for_date(
        self, date_ref: str, granularity: str
    ) -> list[DailyPaperAppearance]:
        """Return all appearances for a specific date — reconstruct historical daily list."""
        stmt = select(DailyPaperAppearance).where(
            DailyPaperAppearance.date_ref == date_ref,
            DailyPaperAppearance.granularity == granularity,
        )
        return list((await self.session.execute(stmt)).scalars().all())
