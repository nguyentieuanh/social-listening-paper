from datetime import datetime, timezone

from sqlalchemy import select

from db.models.lifecycle import TopicLifecycle
from db.repositories.base import BaseRepository


class LifecycleRepository(BaseRepository[TopicLifecycle]):
    model = TopicLifecycle

    async def upsert(self, topic_label: str, bimonth: str, data: dict) -> TopicLifecycle:
        stmt = select(TopicLifecycle).where(
            TopicLifecycle.topic_label == topic_label,
            TopicLifecycle.bimonth == bimonth,
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            existing.computed_at = datetime.now(timezone.utc).replace(tzinfo=None)
            return existing
        record = TopicLifecycle(
            topic_label=topic_label, bimonth=bimonth, computed_at=datetime.now(timezone.utc).replace(tzinfo=None), **data
        )
        return await self.add(record)

    async def latest_for_topic(self, topic_label: str) -> TopicLifecycle | None:
        stmt = (
            select(TopicLifecycle)
            .where(TopicLifecycle.topic_label == topic_label)
            .order_by(TopicLifecycle.computed_at.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
