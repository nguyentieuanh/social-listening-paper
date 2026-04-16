from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.engine import Base

T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    model: type[T]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, instance: T) -> T:
        self.session.add(instance)
        await self.session.flush()
        return instance

    async def get_by_id(self, pk: int) -> T | None:
        return await self.session.get(self.model, pk)

    async def list_all(self, limit: int = 100) -> list[T]:
        stmt = select(self.model).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
