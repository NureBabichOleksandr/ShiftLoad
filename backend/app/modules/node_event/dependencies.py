from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.node.dependencies import get_node_service
from app.modules.node.service import NodeService
from app.modules.node_event.repository import NodeEventRepository
from app.modules.node_event.service import NodeEventService


async def get_node_event_repository(session: SessionDep) -> NodeEventRepository:
    return NodeEventRepository(session)


async def get_node_event_service(
    event_repo: Annotated[NodeEventRepository, Depends(get_node_event_repository)],
    node_service: Annotated[NodeService, Depends(get_node_service)],
) -> NodeEventService:
    return NodeEventService(event_repo, node_service)
