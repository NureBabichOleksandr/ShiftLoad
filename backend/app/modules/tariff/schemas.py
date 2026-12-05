import uuid
from datetime import time
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator


def _whole_minute(value: time) -> time:  # sync: Pydantic validator
    if value.second or value.microsecond or value.tzinfo is not None:
        raise ValueError("Use local time with minute precision, e.g. 23:00")
    return value


ZoneTime = Annotated[time, AfterValidator(_whole_minute)]
Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=4)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$", description="ISO 4217")]


class TariffCreate(BaseModel):
    site_id: uuid.UUID
    start_time: ZoneTime = Field(description="Zone start, local time of the site")
    end_time: ZoneTime = Field(description="Zone end; may cross midnight")
    price_per_kwh: Price
    currency: Currency = "UAH"

    @model_validator(mode="after")
    def non_empty_zone(self) -> Self:  # sync: Pydantic validator
        if self.start_time == self.end_time:
            raise ValueError("end_time must differ from start_time")
        return self


class TariffUpdate(BaseModel):
    start_time: ZoneTime | None = None
    end_time: ZoneTime | None = None
    price_per_kwh: Price | None = None
    currency: Currency | None = None


class TariffRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tariff_id: uuid.UUID
    site_id: uuid.UUID
    start_time: time
    end_time: time
    price_per_kwh: Decimal
    currency: str
