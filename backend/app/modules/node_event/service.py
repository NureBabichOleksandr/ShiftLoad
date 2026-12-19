import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from app.core.exceptions import BadRequestException
from app.core.schemas import PageParams
from app.modules.node.models import Node
from app.modules.node.service import NodeService
from app.modules.node_event.enums import NodeEventKind
from app.modules.node_event.models import NodeEvent
from app.modules.node_event.repository import NodeEventRepository
from app.modules.node_event.schemas import NodeEventBatch

CLOCK_SKEW = timedelta(minutes=5)


class NodeEventService:
    """Intake of the node event log and reading it back for the site members."""

    def __init__(self, event_repo: NodeEventRepository, node_service: NodeService) -> None:
        self.event_repo = event_repo
        self.node_service = node_service

    async def ingest(self, node: Node, batch: NodeEventBatch) -> tuple[int, int]:
        """Returns (received, inserted). Duplicates in the batch and in the DB are stored once."""
        latest_allowed = datetime.now(UTC) + CLOCK_SKEW
        if any(item.occurred_at > latest_allowed for item in batch.items):
            raise BadRequestException("occurred_at is in the future; check the node clock")
        unique = {
            (item.occurred_at.astimezone(UTC), item.kind, item.channel_no): item.model_dump()
            for item in batch.items
        }
        inserted = await self.event_repo.insert_ignore_duplicates(
            node.node_id, list(unique.values())
        )
        return len(batch.items), inserted

    async def list_for_node(
        self,
        user_id: uuid.UUID,
        node_id: uuid.UUID,
        *,
        kind: NodeEventKind | None,
        params: PageParams,
    ) -> tuple[Sequence[NodeEvent], int]:
        await self.node_service.get(user_id, node_id)
        return await self.event_repo.list_for_node(
            node_id, kind=kind, offset=params.offset, limit=params.limit
        )
