import uuid
from collections.abc import Sequence

from app.core.exceptions import NotFoundException
from app.core.schemas import PageParams
from app.modules.forecasting.models import Forecast
from app.modules.forecasting.repository import ForecastRepository
from app.modules.forecasting.schemas import ForecastCreate
from app.modules.site.service import SiteService


class ForecastingService:
    """24-hour generation and demand forecasts (MF-5).

    Automatic calculation (weather adapter, simulator) is a later stage; for now
    a forecast is created through the API, e.g. as a test scenario (source=scenario).
    """

    def __init__(self, forecast_repo: ForecastRepository, site_service: SiteService) -> None:
        self.forecast_repo = forecast_repo
        self.site_service = site_service

    async def create(self, user_id: uuid.UUID, data: ForecastCreate) -> Forecast:
        await self.site_service.require_access(user_id, data.site_id, owner=True)
        return await self.forecast_repo.create_with_hours(
            site_id=data.site_id,
            source=data.source,
            horizon_start=data.horizon_start,
            hours=[hour.model_dump() for hour in data.hours],
        )

    async def get(
        self, user_id: uuid.UUID, forecast_id: uuid.UUID, *, owner: bool = False
    ) -> Forecast:
        forecast = await self.forecast_repo.get_with_hours(forecast_id)
        if forecast is None:
            raise NotFoundException("Forecast not found")
        await self.site_service.require_access(user_id, forecast.site_id, owner=owner)
        return forecast

    async def list_for_site(
        self, user_id: uuid.UUID, site_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Forecast], int]:
        await self.site_service.require_access(user_id, site_id)
        return await self.forecast_repo.list_for_site(
            site_id, offset=params.offset, limit=params.limit
        )

    async def site_forecast_ids(self, site_id: uuid.UUID) -> list[uuid.UUID]:
        """Internal call (planning): no access check."""
        return await self.forecast_repo.list_ids_for_site(site_id)

    async def delete(self, user_id: uuid.UUID, forecast_id: uuid.UUID) -> None:
        forecast = await self.get(user_id, forecast_id, owner=True)
        # forecast hours and plans are removed by ON DELETE CASCADE
        await self.forecast_repo.delete(forecast)
