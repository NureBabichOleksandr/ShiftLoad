import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from app.core.exceptions import BadRequestException
from app.core.schemas import PageParams
from app.modules.node.models import Node
from app.modules.node.service import NodeService
from app.modules.telemetry.models import ChannelMeasurement, Measurement
from app.modules.telemetry.repository import ChannelMeasurementRepository, MeasurementRepository
from app.modules.telemetry.schemas import MeasurementBatch

# allowed clock skew of the node
CLOCK_SKEW = timedelta(minutes=5)
MAX_QUERY_RANGE = timedelta(days=31)


class TelemetryService:
    """Intake of measurements from nodes and reading of the archive."""

    def __init__(
        self,
        measurement_repo: MeasurementRepository,
        channel_repo: ChannelMeasurementRepository,
        node_service: NodeService,
    ) -> None:
        self.measurement_repo = measurement_repo
        self.channel_repo = channel_repo
        self.node_service = node_service

    async def ingest(self, node: Node, batch: MeasurementBatch) -> tuple[int, int]:
        """Returns (received, inserted). Duplicates in the batch and in the DB are stored once.

        Channel readings are stored next to the bus measurement with the same timestamp.
        """
        latest_allowed = datetime.now(UTC) + CLOCK_SKEW
        if any(item.measured_at > latest_allowed for item in batch.items):
            raise BadRequestException("measured_at is in the future; check the node clock")
        # within a batch keep the last value for each timestamp
        unique = {item.measured_at.astimezone(UTC): item for item in batch.items}
        inserted = await self.measurement_repo.insert_ignore_duplicates(
            node.node_id, [item.model_dump(exclude={"channels"}) for item in unique.values()]
        )
        channel_rows = [
            {"measured_at": measured_at, **channel.model_dump()}
            for measured_at, item in unique.items()
            for channel in item.channels
        ]
        await self.channel_repo.insert_ignore_duplicates(node.node_id, channel_rows)
        return len(batch.items), inserted

    async def list_channels_for_node(
        self,
        user_id: uuid.UUID,
        node_id: uuid.UUID,
        *,
        start: datetime,
        end: datetime,
        channel_no: int | None,
        params: PageParams,
    ) -> tuple[Sequence[ChannelMeasurement], int]:
        await self.node_service.get(user_id, node_id)
        self._check_range(start, end)
        return await self.channel_repo.list_for_node(
            node_id,
            start=start,
            end=end,
            channel_no=channel_no,
            offset=params.offset,
            limit=params.limit,
        )

    @staticmethod
    def _check_range(start: datetime, end: datetime) -> None:
        if start >= end:
            raise BadRequestException("'from' must be earlier than 'to'")
        if end - start > MAX_QUERY_RANGE:
            raise BadRequestException("Query range must not exceed 31 days")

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
        self._check_range(start, end)
        return await self.measurement_repo.list_for_node(
            node_id, start=start, end=end, offset=params.offset, limit=params.limit
        )
