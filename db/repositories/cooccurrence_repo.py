from datetime import datetime, timezone

from sqlalchemy import select

from db.models.cooccurrence import TopicCooccurrence
from db.repositories.base import BaseRepository


class CooccurrenceRepository(BaseRepository[TopicCooccurrence]):
    model = TopicCooccurrence

    @staticmethod
    def _ordered(a: str, b: str) -> tuple[str, str]:
        """Enforce topic_a < topic_b alphabetically to avoid duplicate pairs."""
        return (a, b) if a <= b else (b, a)

    async def increment(self, topic_a: str, topic_b: str) -> TopicCooccurrence:
        t_a, t_b = self._ordered(topic_a, topic_b)
        stmt = select(TopicCooccurrence).where(
            TopicCooccurrence.topic_a == t_a, TopicCooccurrence.topic_b == t_b
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.raw_count += 1
            existing.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
            return existing
        record = TopicCooccurrence(
            topic_a=t_a, topic_b=t_b, raw_count=1, jaccard=0.0, updated_at=datetime.now(timezone.utc).replace(tzinfo=None)
        )
        return await self.add(record)

    async def update_jaccard(self, topic_a: str, topic_b: str, jaccard: float) -> None:
        t_a, t_b = self._ordered(topic_a, topic_b)
        stmt = select(TopicCooccurrence).where(
            TopicCooccurrence.topic_a == t_a, TopicCooccurrence.topic_b == t_b
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.jaccard = jaccard
            existing.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

    async def get_matrix(self) -> dict[tuple[str, str], int]:
        """Load full co-occurrence matrix for novelty scoring."""
        records = await self.list_all(limit=10_000)
        return {(r.topic_a, r.topic_b): r.raw_count for r in records}
