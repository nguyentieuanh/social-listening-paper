from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from db.models.report_cache import ReportCache
from db.repositories.base import BaseRepository


class ReportCacheRepository(BaseRepository[ReportCache]):
    model = ReportCache

    async def get(self, granularity: str, date_ref: str) -> ReportCache | None:
        stmt = select(ReportCache).where(
            ReportCache.granularity == granularity,
            ReportCache.date_ref == date_ref,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def upsert(
        self,
        granularity: str,
        date_ref: str,
        report_json: str,
        validation_score: float,
        validation_notes: str,
        web_evidence: str,
        llm_used: bool,
    ) -> ReportCache:
        """Insert or replace cache entry for a period (upsert on unique key)."""
        existing = await self.get(granularity, date_ref)
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        if existing:
            existing.report_json = report_json
            existing.validation_score = validation_score
            existing.validation_notes = validation_notes
            existing.web_evidence = web_evidence
            existing.llm_used = llm_used
            existing.created_at = now
            return existing

        record = ReportCache(
            granularity=granularity,
            date_ref=date_ref,
            report_json=report_json,
            validation_score=validation_score,
            validation_notes=validation_notes,
            web_evidence=web_evidence,
            llm_used=llm_used,
            created_at=now,
        )
        self.session.add(record)
        await self.session.flush()
        return record
