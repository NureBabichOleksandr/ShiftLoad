import math
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.core.exceptions import BadRequestException, NotFoundException
from app.core.schemas import PageParams
from app.modules.forecasting.enums import ForecastSource
from app.modules.forecasting.models import Forecast
from app.modules.forecasting.repository import ForecastRepository
from app.modules.forecasting.schemas import ForecastCreate, ForecastGenerate
from app.modules.site.service import SiteService
from app.modules.telemetry.repository import MeasurementRepository

SUNRISE_HOUR, SUNSET_HOUR = 6, 18


class ForecastingService:
    def __init__(
        self,
        forecast_repo: ForecastRepository,
        site_service: SiteService,
        measurement_repo: MeasurementRepository,
    ) -> None:
        self.forecast_repo = forecast_repo
        self.site_service = site_service
        self.measurement_repo = measurement_repo

    async def create(self, user_id: uuid.UUID, data: ForecastCreate) -> Forecast:
        await self.site_service.require_access(user_id, data.site_id, owner=True)
        return await self.forecast_repo.create_with_hours(
            site_id=data.site_id,
            source=data.source,
            horizon_start=data.horizon_start,
            hours=[hour.model_dump() for hour in data.hours],
        )

    async def generate(self, user_id: uuid.UUID, data: ForecastGenerate) -> Forecast:
        """24 h forecast from history (source=historical).

        Demand: average power per hour of day measured by the site's nodes over `history_days`.
        Generation: the simulated PV - peak power times the illuminance profile of the same
        history, or a clear-sky half-sine between 06:00 and 18:00 when no illuminance was sent.
        """
        site = await self.site_service.require_access(user_id, data.site_id, owner=True)
        now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        profile = await self.measurement_repo.hourly_profile(
            site.site_id, since=now - timedelta(days=data.history_days), tz=site.timezone
        )
        if not profile:
            raise BadRequestException(
                "No telemetry history for this site; nodes must send data first"
            )
        max_lux = max((lux for _, lux in profile.values() if lux), default=None)
        tz = ZoneInfo(site.timezone)
        peak = float(site.pv_peak_power_w)
        hours = []
        for i in range(24):
            start = now + timedelta(hours=i)
            local_hour = start.astimezone(tz).hour
            power_w, lux = profile.get(local_hour, (0.0, None))
            if max_lux and lux is not None:
                factor = lux / max_lux
            elif SUNRISE_HOUR <= local_hour < SUNSET_HOUR:
                factor = math.sin(
                    math.pi * (local_hour + 0.5 - SUNRISE_HOUR) / (SUNSET_HOUR - SUNRISE_HOUR)
                )
            else:
                factor = 0.0
            hours.append(
                {
                    "hour_start": start,
                    "demand_wh": Decimal(str(round(power_w, 2))),
                    "generation_wh": Decimal(str(round(peak * factor, 2))),
                }
            )
        return await self.forecast_repo.create_with_hours(
            site_id=site.site_id,
            source=ForecastSource.HISTORICAL,
            horizon_start=now,
            hours=hours,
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
