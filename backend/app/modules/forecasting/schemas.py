import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.modules.forecasting.enums import ForecastSource

HORIZON = timedelta(hours=24)
EnergyWh = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


def _whole_hour(value: datetime) -> datetime:  # sync: Pydantic validator
    if value.minute or value.second or value.microsecond:
        raise ValueError("must be at a whole hour, e.g. 2026-12-05T13:00:00Z")
    return value


WholeHour = Annotated[AwareDatetime, AfterValidator(_whole_hour)]


class ForecastHourIn(BaseModel):
    hour_start: WholeHour
    demand_wh: EnergyWh
    generation_wh: EnergyWh


class ForecastCreate(BaseModel):
    site_id: uuid.UUID
    source: ForecastSource
    horizon_start: WholeHour = Field(description="First hour of the 24-hour horizon")
    hours: list[ForecastHourIn] = Field(min_length=1, max_length=24)

    @model_validator(mode="after")
    def check_hours(self) -> Self:  # sync: Pydantic validator
        seen: set[datetime] = set()
        for hour in self.hours:
            if not self.horizon_start <= hour.hour_start < self.horizon_start + HORIZON:
                raise ValueError("hour_start must lie within the 24 h horizon")
            if hour.hour_start in seen:
                raise ValueError("Each hour may appear only once")
            seen.add(hour.hour_start)
        return self


class ForecastGenerate(BaseModel):
    """Build a forecast from the telemetry history of the site's nodes."""

    site_id: uuid.UUID
    history_days: int = Field(default=7, ge=1, le=30, description="Telemetry window to average")


class ForecastHourRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hour_start: datetime
    demand_wh: Decimal
    generation_wh: Decimal


class ForecastRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    forecast_id: uuid.UUID
    site_id: uuid.UUID
    source: ForecastSource
    horizon_start: datetime
    created_at: datetime


class ForecastDetail(ForecastRead):
    hours: list[ForecastHourRead]
