import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.forecasting.dependencies import get_forecasting_service
from app.modules.forecasting.schemas import (
    ForecastCreate,
    ForecastDetail,
    ForecastGenerate,
    ForecastRead,
)
from app.modules.forecasting.service import ForecastingService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/forecasts", tags=["forecasting"])

Service = Annotated[ForecastingService, Depends(get_forecasting_service)]


@router.post(
    "",
    response_model=ForecastDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a 24 h forecast with hourly values (owner)",
)
async def create_forecast(
    data: ForecastCreate, user: CurrentUser, service: Service
) -> ForecastDetail:
    return ForecastDetail.model_validate(await service.create(user.user_id, data))


@router.get("", response_model=Page[ForecastRead], summary="List forecasts of a site, newest first")
async def list_forecasts(
    site_id: Annotated[uuid.UUID, Query()],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[ForecastRead]:
    items, total = await service.list_for_site(user.user_id, site_id, params)
    return await build_page(ForecastRead, items, total, params)


@router.post(
    "/generate",
    response_model=ForecastDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Build a 24 h forecast from the telemetry history of the site (owner)",
)
async def generate_forecast(
    data: ForecastGenerate, user: CurrentUser, service: Service
) -> ForecastDetail:
    return ForecastDetail.model_validate(await service.generate(user.user_id, data))


@router.get(
    "/{forecast_id}", response_model=ForecastDetail, summary="Get a forecast with its hours"
)
async def get_forecast(
    forecast_id: uuid.UUID, user: CurrentUser, service: Service
) -> ForecastDetail:
    return ForecastDetail.model_validate(await service.get(user.user_id, forecast_id))


@router.delete(
    "/{forecast_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a forecast and its plans (owner)",
)
async def delete_forecast(forecast_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, forecast_id)
