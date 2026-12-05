from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.device.repository import DeviceRepository
from app.modules.device.service import DeviceService
from app.modules.node.dependencies import get_node_repository
from app.modules.node.repository import NodeRepository
from app.modules.site.dependencies import get_site_service
from app.modules.site.service import SiteService


async def get_device_repository(session: SessionDep) -> DeviceRepository:
    return DeviceRepository(session)


async def get_device_service(
    device_repo: Annotated[DeviceRepository, Depends(get_device_repository)],
    node_repo: Annotated[NodeRepository, Depends(get_node_repository)],
    site_service: Annotated[SiteService, Depends(get_site_service)],
) -> DeviceService:
    return DeviceService(device_repo, node_repo, site_service)
