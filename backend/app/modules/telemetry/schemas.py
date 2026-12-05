import uuid
from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class MeasurementIn(BaseModel):
    measured_at: AwareDatetime = Field(description="Measurement time with a time zone (UTC)")
    voltage_v: float = Field(ge=0, le=1000)
    current_a: float = Field(ge=0, le=1000)
    illuminance_lux: float | None = Field(default=None, ge=0, le=200_000)
    storage_soc_pct: float | None = Field(default=None, ge=0, le=100)


class MeasurementBatch(BaseModel):
    """A batch of node measurements; resending after a connection loss is safe."""

    items: list[MeasurementIn] = Field(min_length=1, max_length=1000)


class BatchResult(BaseModel):
    received: int
    inserted: int
    duplicates: int = Field(description="Already stored earlier (resent)")


class MeasurementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    node_id: uuid.UUID
    measured_at: datetime
    voltage_v: float
    current_a: float
    illuminance_lux: float | None
    storage_soc_pct: float | None
