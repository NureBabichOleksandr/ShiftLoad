import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from app.core.exceptions import BadRequestException
from app.core.schemas import PageParams
from app.modules.node.models import Node
from app.modules.node.service import NodeService
from app.modules.telemetry.models import Measurement
from app.modules.telemetry.repository import MeasurementRepository
from app.modules.telemetry.schemas import MeasurementBatch

# allowed clock skew of the node
CLOCK_SKEW = timedelta(minutes=5)
MAX_QUERY_RANGE = timedelta(days=31)


class TelemetryService:
    """Intake of measurements from nodes (MF-1, MF-3) and reading of the archive (MF-5)."""

    def __init__(self, measurement_repo: MeasurementRepository, node_service: NodeService) -> None:
        self.measurement_repo = measurement_repo
        self.node_service = node_service

    async def ingest(self, node: Node, batch: MeasurementBatch) -> tuple[int, int]:
        """Returns (received, inserted). Duplicates in the batch and in the DB are stored once."""
        latest_allowed = datetime.now(UTC) + CLOCK_SKEW
        if any(item.measured_at > latest_allowed for item in batch.items):
            raise BadRequestException("measured_at is in the future; check the node clock")
        # within a batch keep the last value for each timestamp
        unique = {item.measured_at.astimezone(UTC): item.model_dump() for item in batch.items}
        inserted = await self.measurement_repo.insert_ignore_duplicates(
            node.node_id, list(unique.values())
        )
        return len(batch.items), inserted

    async def list_for_node(
        self,
        user_id: uuid.UUID,
        node_id: uuid.UUID,
        *,
        start: datetime,
        end: datetime,
        params: PageParams,
    ) -> tuple[Sequence[Measurement], int]:
        await self.node_service.get(user_id, node_id)
        if start >= end:
            raise BadRequestException("'from' must be earlier than 'to'")
        if end - start > MAX_QUERY_RANGE:
            raise BadRequestException("Query range must not exceed 31 days")
        return await self.measurement_repo.list_for_node(
            node_id, start=start, end=end, offset=params.offset, limit=params.limit
        )
