import json
from datetime import date

from sqlalchemy import select

from db.models.topic import TopicRecord
from db.repositories.base import BaseRepository


class TopicRepository(BaseRepository[TopicRecord]):
    model = TopicRecord

    async def upsert(self, label: str, granularity: str, seen_date: date) -> TopicRecord:
        stmt = select(TopicRecord).where(
            TopicRecord.label == label, TopicRecord.granularity == granularity
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.paper_count += 1
            existing.last_seen = seen_date
            counts = json.loads(existing.monthly_counts or "{}")
            month_key = seen_date.strftime("%Y-%m")
            counts[month_key] = counts.get(month_key, 0) + 1
            existing.monthly_counts = json.dumps(counts)
            return existing

        month_key = seen_date.strftime("%Y-%m")
        record = TopicRecord(
            label=label,
            granularity=granularity,
            paper_count=1,
            first_seen=seen_date,
            last_seen=seen_date,
            monthly_counts=json.dumps({month_key: 1}),
        )
        return await self.add(record)

    async def get_fine_topics(self, limit: int = 200) -> list[TopicRecord]:
        stmt = (
            select(TopicRecord)
            .where(TopicRecord.granularity == "fine")
            .order_by(TopicRecord.paper_count.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_counts(self) -> dict[str, int]:
        """Load topic label → paper_count for PMI novelty scoring."""
        records = await self.list_all(limit=10_000)
        return {r.label: r.paper_count for r in records}
