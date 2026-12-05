import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.telemetry.models import Measurement


class MeasurementRepository(BaseRepository[Measurement]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Measurement, session)

    async def insert_ignore_duplicates(
        self, node_id: uuid.UUID, rows: Sequence[dict[str, Any]]
    ) -> int:
        """INSERT ... ON CONFLICT DO NOTHING (AD-6). Returns the number of new rows."""
        stmt = (
            insert(Measurement)
            .values([{**row, "node_id": node_id} for row in rows])
            .on_conflict_do_nothing(index_elements=["node_id", "measured_at"])
            .returning(Measurement.measured_at)
        )
        result = await self.session.execute(stmt)
        return len(result.all())

    async def list_for_node(
        self,
        node_id: uuid.UUID,
        *,
        start: datetime,
        end: datetime,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[Measurement], int]:
        stmt = (
            select(Measurement)
            .where(
                Measurement.node_id == node_id,
                Measurement.measured_at >= start,
                Measurement.measured_at < end,
            )
            .order_by(Measurement.measured_at.desc())
        )
        return await self.paginate(stmt, offset=offset, limit=limit)
