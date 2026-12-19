import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.node.dependencies import CurrentNode
from app.modules.node_event.dependencies import get_node_event_service
from app.modules.node_event.enums import NodeEventKind
from app.modules.node_event.schemas import NodeEventBatch, NodeEventRead
from app.modules.node_event.service import NodeEventService
from app.modules.telemetry.schemas import BatchResult
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/nodes", tags=["node events"])

Service = Annotated[NodeEventService, Depends(get_node_event_service)]


@router.post(
    "/self/events",
    response_model=BatchResult,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a batch of events from the node log (node, X-Device-Key); idempotent",
)
async def upload_events(batch: NodeEventBatch, node: CurrentNode, service: Service) -> BatchResult:
    received, inserted = await service.ingest(node, batch)
    return BatchResult(received=received, inserted=inserted, duplicates=received - inserted)


@router.get(
    "/{node_id}/events",
    response_model=Page[NodeEventRead],
    summary="Events of a node, newest first",
)
async def list_events(
    node_id: uuid.UUID,
    user: CurrentUser,
    service: Service,
    params: PageDep,
    kind: Annotated[NodeEventKind | None, Query()] = None,
) -> Page[NodeEventRead]:
    items, total = await service.list_for_node(user.user_id, node_id, kind=kind, params=params)
    return await build_page(NodeEventRead, items, total, params)
