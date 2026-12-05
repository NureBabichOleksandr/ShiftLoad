import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.tariff.dependencies import get_tariff_service
from app.modules.tariff.schemas import TariffCreate, TariffRead, TariffUpdate
from app.modules.tariff.service import TariffService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/tariffs", tags=["tariffs"])

Service = Annotated[TariffService, Depends(get_tariff_service)]


@router.post(
    "",
    response_model=TariffRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a tariff zone to a site (owner)",
)
async def create_tariff(data: TariffCreate, user: CurrentUser, service: Service) -> TariffRead:
    return TariffRead.model_validate(await service.create(user.user_id, data))


@router.get("", response_model=Page[TariffRead], summary="List tariff zones of a site")
async def list_tariffs(
    site_id: Annotated[uuid.UUID, Query()],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[TariffRead]:
    items, total = await service.list_for_site(user.user_id, site_id, params)
    return await build_page(TariffRead, items, total, params)


@router.get("/{tariff_id}", response_model=TariffRead, summary="Get a tariff zone")
async def get_tariff(tariff_id: uuid.UUID, user: CurrentUser, service: Service) -> TariffRead:
    return TariffRead.model_validate(await service.get(user.user_id, tariff_id))


@router.patch("/{tariff_id}", response_model=TariffRead, summary="Update a tariff zone (owner)")
async def update_tariff(
    tariff_id: uuid.UUID, data: TariffUpdate, user: CurrentUser, service: Service
) -> TariffRead:
    return TariffRead.model_validate(await service.update(user.user_id, tariff_id, data))


@router.delete(
    "/{tariff_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a tariff zone (owner)",
)
async def delete_tariff(tariff_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, tariff_id)
