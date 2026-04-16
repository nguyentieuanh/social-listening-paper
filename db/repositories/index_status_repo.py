from datetime import datetime, timezone

from db.models.index_status import IndexStatus
from db.repositories.base import BaseRepository


class IndexStatusRepository(BaseRepository[IndexStatus]):
    model = IndexStatus

    async def get(self, paper_id: str) -> IndexStatus | None:
        return await self.session.get(IndexStatus, paper_id)

    async def upsert(self, paper_id: str, content_hash: str, chunk_ids: list[str]) -> IndexStatus:
        import json

        existing = await self.get(paper_id)
        if existing:
            existing.content_hash = content_hash
            existing.indexed_at = datetime.now(timezone.utc).replace(tzinfo=None)
            existing.chunk_ids = json.dumps(chunk_ids)
            return existing
        record = IndexStatus(
            paper_id=paper_id,
            content_hash=content_hash,
            indexed_at=datetime.now(timezone.utc).replace(tzinfo=None),
            chunk_ids=json.dumps(chunk_ids),
        )
        return await self.add(record)

    async def is_stale(self, paper_id: str, current_hash: str) -> bool:
        existing = await self.get(paper_id)
        if existing is None:
            return True
        return existing.content_hash != current_hash
