import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.storage.dependencies import get_storage_service
from app.modules.storage.schemas import StorageCreate, StorageRead, StorageUpdate
from app.modules.storage.service import StorageService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/storages", tags=["storages"])

Service = Annotated[StorageService, Depends(get_storage_service)]


@router.post(
    "",
    response_model=StorageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a storage to a site (owner)",
)
async def create_storage(data: StorageCreate, user: CurrentUser, service: Service) -> StorageRead:
    return StorageRead.model_validate(await service.create(user.user_id, data))


@router.get("", response_model=Page[StorageRead], summary="List storages of a site")
async def list_storages(
    site_id: Annotated[uuid.UUID, Query()],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[StorageRead]:
    items, total = await service.list_for_site(user.user_id, site_id, params)
    return await build_page(StorageRead, items, total, params)


@router.get("/{storage_id}", response_model=StorageRead, summary="Get a storage")
async def get_storage(storage_id: uuid.UUID, user: CurrentUser, service: Service) -> StorageRead:
    return StorageRead.model_validate(await service.get(user.user_id, storage_id))


@router.patch("/{storage_id}", response_model=StorageRead, summary="Update a storage (owner)")
async def update_storage(
    storage_id: uuid.UUID, data: StorageUpdate, user: CurrentUser, service: Service
) -> StorageRead:
    return StorageRead.model_validate(await service.update(user.user_id, storage_id, data))


@router.delete(
    "/{storage_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a storage (owner)"
)
async def delete_storage(storage_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, storage_id)
