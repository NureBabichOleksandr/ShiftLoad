import uuid
from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.device.models import Device


class DeviceRepository(BaseRepository[Device]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Device, session)

    async def list_for_site(
        self, site_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Device], int]:
        stmt = (
            select(Device).where(Device.site_id == site_id).order_by(Device.priority, Device.name)
        )
        return await self.paginate(stmt, offset=offset, limit=limit)

    async def list_all_for_site(self, site_id: uuid.UUID) -> Sequence[Device]:
        result = await self.session.execute(select(Device).where(Device.site_id == site_id))
        return result.scalars().all()

    async def get_by_channel(self, node_id: uuid.UUID, channel_no: int) -> Device | None:
        return await self.session.scalar(
            select(Device).where(Device.node_id == node_id, Device.channel_no == channel_no)
        )

    async def list_for_node(self, node_id: uuid.UUID) -> Sequence[Device]:
        result = await self.session.execute(
            select(Device).where(Device.node_id == node_id).order_by(Device.channel_no)
        )
        return result.scalars().all()

    async def release_node(self, node_id: uuid.UUID) -> None:
        """Detaches a device from its node: node_id and channel_no are cleared only together."""
        await self.session.execute(
            update(Device).where(Device.node_id == node_id).values(node_id=None, channel_no=None)
        )

    async def get_many(self, device_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, Device]:
        if not device_ids:
            return {}
        result = await self.session.execute(
            select(Device).where(Device.device_id.in_(set(device_ids)))
        )
        return {d.device_id: d for d in result.scalars().all()}
