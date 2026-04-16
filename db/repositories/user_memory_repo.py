import json
from datetime import datetime, timezone

from db.models.user_memory import UserMemory
from db.repositories.base import BaseRepository


class UserMemoryRepository(BaseRepository[UserMemory]):
    model = UserMemory

    async def get(self, user_id: str) -> UserMemory | None:
        return await self.session.get(UserMemory, user_id)

    async def upsert(self, user_id: str, memory: dict) -> UserMemory:
        existing = await self.get(user_id)
        if existing:
            existing.memory_json = json.dumps(memory)
            existing.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
            return existing
        record = UserMemory(
            user_id=user_id,
            memory_json=json.dumps(memory),
            updated_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        return await self.add(record)
