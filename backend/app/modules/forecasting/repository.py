import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.repositories import BaseRepository
from app.modules.forecasting.models import Forecast, ForecastHour


class ForecastRepository(BaseRepository[Forecast]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Forecast, session)

    async def get_with_hours(self, forecast_id: uuid.UUID) -> Forecast | None:
        return await self.session.scalar(
            select(Forecast)
            .options(selectinload(Forecast.hours))
            .where(Forecast.forecast_id == forecast_id)
            .execution_options(populate_existing=True)
        )

    async def create_with_hours(
        self, *, hours: Sequence[dict[str, Any]], **fields: Any
    ) -> Forecast:
        forecast = Forecast(**fields, hours=[ForecastHour(**hour) for hour in hours])
        self.session.add(forecast)
        await self.session.flush()
        created = await self.get_with_hours(forecast.forecast_id)
        assert created is not None
        return created

    async def list_for_site(
        self, site_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Forecast], int]:
        stmt = (
            select(Forecast).where(Forecast.site_id == site_id).order_by(Forecast.created_at.desc())
        )
        return await self.paginate(stmt, offset=offset, limit=limit)

    async def list_ids_for_site(self, site_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self.session.execute(
            select(Forecast.forecast_id).where(Forecast.site_id == site_id)
        )
        return list(result.scalars().all())
