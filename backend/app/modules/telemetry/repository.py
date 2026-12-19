import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.node.models import Node
from app.modules.telemetry.models import ChannelMeasurement, Measurement


class ChannelMeasurementRepository(BaseRepository[ChannelMeasurement]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(ChannelMeasurement, session)

    async def insert_ignore_duplicates(
        self, node_id: uuid.UUID, rows: Sequence[dict[str, Any]]
    ) -> int:
        """INSERT ... ON CONFLICT DO NOTHING, so a resent batch is stored once."""
        if not rows:
            return 0
        stmt = (
            insert(ChannelMeasurement)
            .values([{**row, "node_id": node_id} for row in rows])
            .on_conflict_do_nothing(index_elements=["node_id", "measured_at", "channel_no"])
            .returning(ChannelMeasurement.measured_at)
        )
        result = await self.session.execute(stmt)
        return len(result.all())

    async def list_for_node(
        self,
        node_id: uuid.UUID,
        *,
        start: datetime,
        end: datetime,
        channel_no: int | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[ChannelMeasurement], int]:
        stmt = select(ChannelMeasurement).where(
            ChannelMeasurement.node_id == node_id,
            ChannelMeasurement.measured_at >= start,
            ChannelMeasurement.measured_at < end,
        )
        if channel_no is not None:
            stmt = stmt.where(ChannelMeasurement.channel_no == channel_no)
        stmt = stmt.order_by(ChannelMeasurement.measured_at.desc(), ChannelMeasurement.channel_no)
        return await self.paginate(stmt, offset=offset, limit=limit)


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

    async def hourly_profile(
        self, site_id: uuid.UUID, *, since: datetime, tz: str
    ) -> dict[int, tuple[float, float | None]]:
        """Average power (W) and illuminance (lux) per local hour of day over all nodes of a site.

        Power is voltage * current averaged per node and hour, then summed over the nodes.
        """
        local_hour = func.extract("hour", func.timezone(tz, Measurement.measured_at))
        per_node = (
            select(
                Measurement.node_id,
                local_hour.label("hour"),
                func.avg(Measurement.voltage_v * Measurement.current_a).label("power_w"),
                func.avg(Measurement.illuminance_lux).label("lux"),
            )
            .join(Node, Node.node_id == Measurement.node_id)
            .where(Node.site_id == site_id, Measurement.measured_at >= since)
            .group_by(Measurement.node_id, local_hour)
            .subquery()
        )
        result = await self.session.execute(
            select(
                per_node.c.hour, func.sum(per_node.c.power_w), func.avg(per_node.c.lux)
            ).group_by(per_node.c.hour)
        )
        return {
            int(hour): (float(power or 0), None if lux is None else float(lux))
            for hour, power, lux in result.all()
        }
