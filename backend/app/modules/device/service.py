import uuid
from collections.abc import Sequence
from typing import Any

from app.core.schemas import PageParams
from app.modules.device.exceptions import (
    ChannelTakenError,
    DeviceNotFoundError,
    InvalidDeviceConfigError,
    NodeNotOnSiteError,
)
from app.modules.device.models import Device
from app.modules.device.repository import DeviceRepository
from app.modules.device.schemas import DeviceCreate, DeviceUpdate
from app.modules.node.repository import NodeRepository
from app.modules.site.service import SiteService

NULLABLE_FIELDS = frozenset({"node_id", "channel_no", "window_start", "window_end"})


class DeviceService:
    """Flexible loads of a site. Only the owner changes them; members read them."""

    def __init__(
        self,
        device_repo: DeviceRepository,
        node_repo: NodeRepository,
        site_service: SiteService,
    ) -> None:
        self.device_repo = device_repo
        self.node_repo = node_repo
        self.site_service = site_service

    async def create(self, user_id: uuid.UUID, data: DeviceCreate) -> Device:
        await self.site_service.require_access(user_id, data.site_id, owner=True)
        await self._check_channel(data.site_id, data.node_id, data.channel_no)
        return await self.device_repo.create(**data.model_dump())

    async def list_for_site(
        self, user_id: uuid.UUID, site_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Device], int]:
        await self.site_service.require_access(user_id, site_id)
        return await self.device_repo.list_for_site(
            site_id, offset=params.offset, limit=params.limit
        )

    async def get(self, user_id: uuid.UUID, device_id: uuid.UUID, *, owner: bool = False) -> Device:
        device = await self.device_repo.get_by_id(device_id)
        if device is None:
            raise DeviceNotFoundError()
        await self.site_service.require_access(user_id, device.site_id, owner=owner)
        return device

    async def update(self, user_id: uuid.UUID, device_id: uuid.UUID, data: DeviceUpdate) -> Device:
        device = await self.get(user_id, device_id, owner=True)
        changes: dict[str, Any] = {
            key: value
            for key, value in data.model_dump(exclude_unset=True).items()
            if value is not None or key in NULLABLE_FIELDS
        }
        merged = {
            key: changes.get(key, getattr(device, key))
            for key in ("node_id", "channel_no", "window_start", "window_end")
        }
        if (merged["node_id"] is None) != (merged["channel_no"] is None):
            raise InvalidDeviceConfigError("node_id and channel_no must be set together")
        if (merged["window_start"] is None) != (merged["window_end"] is None):
            raise InvalidDeviceConfigError("window_start and window_end must be set together")
        if merged["window_start"] is not None and merged["window_start"] == merged["window_end"]:
            raise InvalidDeviceConfigError("window_end must differ from window_start")
        if "node_id" in changes or "channel_no" in changes:
            await self._check_channel(
                device.site_id, merged["node_id"], merged["channel_no"], exclude=device.device_id
            )
        return await self.device_repo.update(device, exclude_none=False, **changes)

    async def delete(self, user_id: uuid.UUID, device_id: uuid.UUID) -> None:
        device = await self.get(user_id, device_id, owner=True)
        await self.device_repo.delete(device)

    async def _check_channel(
        self,
        site_id: uuid.UUID,
        node_id: uuid.UUID | None,
        channel_no: int | None,
        *,
        exclude: uuid.UUID | None = None,
    ) -> None:
        if node_id is None or channel_no is None:
            return
        node = await self.node_repo.get_by_id(node_id)
        if node is None or node.site_id != site_id:
            raise NodeNotOnSiteError()
        occupant = await self.device_repo.get_by_channel(node_id, channel_no)
        if occupant is not None and occupant.device_id != exclude:
            raise ChannelTakenError(extra={"device_id": str(occupant.device_id)})
