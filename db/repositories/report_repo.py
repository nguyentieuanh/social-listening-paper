import json
from datetime import datetime, timezone

from sqlalchemy import select

from db.models.report import TrendReportRecord
from db.repositories.base import BaseRepository


class ReportRepository(BaseRepository[TrendReportRecord]):
    model = TrendReportRecord

    async def persist(
        self,
        trace_id: str,
        user_id: str,
        query: str,
        granularity: str,
        date_ref: str,
        report: dict,
        agent_steps_used: int,
        is_partial: bool = False,
    ) -> TrendReportRecord:
        record = TrendReportRecord(
            trace_id=trace_id,
            user_id=user_id,
            query=query,
            granularity=granularity,
            date_ref=date_ref,
            report_json=json.dumps(report, default=str),
            is_partial=is_partial,
            agent_steps_used=agent_steps_used,
            generated_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        return await self.add(record)

    async def get_by_trace(self, trace_id: str) -> TrendReportRecord | None:
        stmt = select(TrendReportRecord).where(TrendReportRecord.trace_id == trace_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()
