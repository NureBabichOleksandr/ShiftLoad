from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyHeader

from app.core.database import SessionDep
from app.core.exceptions import UnauthorizedException
from app.modules.audit.dependencies import get_audit_service
from app.modules.audit.service import AuditService
from app.modules.device.repository import DeviceRepository
from app.modules.node.models import Node
from app.modules.node.repository import NodeRepository
from app.modules.node.service import NodeService
from app.modules.site.dependencies import get_site_service
from app.modules.site.service import SiteService

_device_key = APIKeyHeader(
    name="X-Device-Key", auto_error=False, description="API key of the IoT node"
)


async def get_node_repository(session: SessionDep) -> NodeRepository:
    return NodeRepository(session)


async def get_node_service(
    node_repo: Annotated[NodeRepository, Depends(get_node_repository)],
    session: SessionDep,
    site_service: Annotated[SiteService, Depends(get_site_service)],
    audit_service: Annotated[AuditService, Depends(get_audit_service)],
) -> NodeService:
    # use the device repository directly: device.dependencies imports node.dependencies (cycle)
    return NodeService(node_repo, DeviceRepository(session), site_service, audit_service)


async def get_current_node(
    api_key: Annotated[str | None, Depends(_device_key)],
    service: Annotated[NodeService, Depends(get_node_service)],
) -> Node:
    if not api_key:
        raise UnauthorizedException("Missing X-Device-Key header")
    return await service.authenticate(api_key)


CurrentNode = Annotated[Node, Depends(get_current_node)]
