import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.device.dependencies import get_device_service
from app.modules.device.schemas import DeviceCreate, DeviceRead, DeviceUpdate
from app.modules.device.service import DeviceService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/devices", tags=["devices"])

Service = Annotated[DeviceService, Depends(get_device_service)]


@router.post(
    "",
    response_model=DeviceRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a flexible load to a site (owner)",
)
async def create_device(data: DeviceCreate, user: CurrentUser, service: Service) -> DeviceRead:
    return DeviceRead.model_validate(await service.create(user.user_id, data))


@router.get("", response_model=Page[DeviceRead], summary="List loads of a site")
async def list_devices(
    site_id: Annotated[uuid.UUID, Query()],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[DeviceRead]:
    items, total = await service.list_for_site(user.user_id, site_id, params)
    return await build_page(DeviceRead, items, total, params)


@router.get("/{device_id}", response_model=DeviceRead, summary="Get a load")
async def get_device(device_id: uuid.UUID, user: CurrentUser, service: Service) -> DeviceRead:
    return DeviceRead.model_validate(await service.get(user.user_id, device_id))


@router.patch("/{device_id}", response_model=DeviceRead, summary="Update a load (owner)")
async def update_device(
    device_id: uuid.UUID, data: DeviceUpdate, user: CurrentUser, service: Service
) -> DeviceRead:
    return DeviceRead.model_validate(await service.update(user.user_id, device_id, data))


@router.delete(
    "/{device_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a load (owner)"
)
async def delete_device(device_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, device_id)
