import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.node_event.enums import NodeEventKind
from app.modules.node_event.models import NodeEvent


class NodeEventRepository(BaseRepository[NodeEvent]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(NodeEvent, session)

    async def insert_ignore_duplicates(
        self, node_id: uuid.UUID, rows: Sequence[dict[str, Any]]
    ) -> int:
        """INSERT ... ON CONFLICT DO NOTHING. Returns the number of new rows."""
        stmt = (
            insert(NodeEvent)
            .values([{**row, "node_id": node_id, "event_id": uuid.uuid7()} for row in rows])
            .on_conflict_do_nothing(index_elements=["node_id", "occurred_at", "kind", "channel_no"])
            .returning(NodeEvent.event_id)
        )
        result = await self.session.execute(stmt)
        return len(result.all())

    async def list_for_node(
        self,
        node_id: uuid.UUID,
        *,
        kind: NodeEventKind | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[NodeEvent], int]:
        stmt = select(NodeEvent).where(NodeEvent.node_id == node_id)
        if kind is not None:
            stmt = stmt.where(NodeEvent.kind == kind)
        stmt = stmt.order_by(NodeEvent.occurred_at.desc())
        return await self.paginate(stmt, offset=offset, limit=limit)
