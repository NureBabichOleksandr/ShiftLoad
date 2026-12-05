from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.forecasting.repository import ForecastRepository
from app.modules.forecasting.service import ForecastingService
from app.modules.site.dependencies import get_site_service
from app.modules.site.service import SiteService


async def get_forecast_repository(session: SessionDep) -> ForecastRepository:
    return ForecastRepository(session)


async def get_forecasting_service(
    forecast_repo: Annotated[ForecastRepository, Depends(get_forecast_repository)],
    site_service: Annotated[SiteService, Depends(get_site_service)],
) -> ForecastingService:
    return ForecastingService(forecast_repo, site_service)
