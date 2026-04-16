import json
from datetime import datetime, timezone

from sqlalchemy import select

from db.models.checkpoint import AgentCheckpoint
from db.repositories.base import BaseRepository


class CheckpointRepository(BaseRepository[AgentCheckpoint]):
    model = AgentCheckpoint

    async def save(self, trace_id: str, node_name: str, state: dict) -> AgentCheckpoint:
        record = AgentCheckpoint(
            trace_id=trace_id,
            node_name=node_name,
            state_json=json.dumps(state, default=str),
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        return await self.add(record)

    async def latest_for_trace(self, trace_id: str) -> AgentCheckpoint | None:
        stmt = (
            select(AgentCheckpoint)
            .where(AgentCheckpoint.trace_id == trace_id)
            .order_by(AgentCheckpoint.created_at.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
