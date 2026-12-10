import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.node.dependencies import CurrentNode, get_node_service
from app.modules.node.enums import NodeStatus
from app.modules.node.schemas import NodeCreate, NodeCredentials, NodeRead, NodeUpdate
from app.modules.node.service import NodeService
from app.modules.user.dependencies import CurrentAdmin, CurrentUser

router = APIRouter(prefix="/nodes", tags=["nodes"])

Service = Annotated[NodeService, Depends(get_node_service)]


@router.post(
    "",
    response_model=NodeCredentials,
    status_code=status.HTTP_201_CREATED,
    summary="Register a node and issue its API key (shown once)",
)
async def register_node(data: NodeCreate, user: CurrentUser, service: Service) -> NodeCredentials:
    node, api_key = await service.register(user.user_id, data)
    return NodeCredentials(node=NodeRead.model_validate(node), api_key=api_key)


@router.get("", response_model=Page[NodeRead], summary="List nodes of a site")
async def list_nodes(
    site_id: Annotated[uuid.UUID, Query()],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[NodeRead]:
    items, total = await service.list_for_site(user.user_id, site_id, params)
    return await build_page(NodeRead, items, total, params)


@router.get(
    "/self",
    response_model=NodeRead,
    summary="The calling node itself (X-Device-Key); checks the key and connectivity",
)
async def get_self(node: CurrentNode) -> NodeRead:
    return NodeRead.model_validate(node)


@router.get("/all", response_model=Page[NodeRead], summary="List all nodes of the platform (admin)")
async def list_all_nodes(
    admin: CurrentAdmin,
    service: Service,
    params: PageDep,
    status: Annotated[NodeStatus | None, Query()] = None,
) -> Page[NodeRead]:
    items, total = await service.list_all(status=status, params=params)
    return await build_page(NodeRead, items, total, params)


@router.post(
    "/{node_id}/revoke",
    response_model=NodeRead,
    summary="Decommission a node; its key stops working (admin)",
)
async def revoke_node(node_id: uuid.UUID, admin: CurrentAdmin, service: Service) -> NodeRead:
    return NodeRead.model_validate(await service.revoke(admin.user_id, node_id))


@router.get("/{node_id}", response_model=NodeRead, summary="Get a node")
async def get_node(node_id: uuid.UUID, user: CurrentUser, service: Service) -> NodeRead:
    return NodeRead.model_validate(await service.get(user.user_id, node_id))


@router.patch(
    "/{node_id}",
    response_model=NodeRead,
    summary="Update a node; bind it to a site (site_id) or unbind (site_id: null)",
)
async def update_node(
    node_id: uuid.UUID, data: NodeUpdate, user: CurrentUser, service: Service
) -> NodeRead:
    return NodeRead.model_validate(await service.update(user.user_id, node_id, data))


@router.post(
    "/{node_id}/rotate-key",
    response_model=NodeCredentials,
    summary="Issue a new API key; the old key stops working",
)
async def rotate_key(node_id: uuid.UUID, user: CurrentUser, service: Service) -> NodeCredentials:
    node, api_key = await service.rotate_key(user.user_id, node_id)
    return NodeCredentials(node=NodeRead.model_validate(node), api_key=api_key)


@router.delete(
    "/{node_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a node (site owner)",
)
async def delete_node(node_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, node_id)
