import uuid
from datetime import datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class ChannelMeasurementIn(BaseModel):
    channel_no: int = Field(ge=0, le=31)
    voltage_v: float = Field(ge=0, le=1000)
    current_a: float = Field(ge=0, le=1000)
    is_on: bool = Field(description="Commanded state of the channel at measurement time")


class MeasurementIn(BaseModel):
    measured_at: AwareDatetime = Field(description="Measurement time with a time zone (UTC)")
    voltage_v: float = Field(ge=0, le=1000, description="Common bus voltage")
    current_a: float = Field(ge=0, le=1000, description="Total bus current")
    illuminance_lux: float | None = Field(default=None, ge=0, le=200_000)
    storage_soc_pct: float | None = Field(default=None, ge=0, le=100)
    channels: list[ChannelMeasurementIn] = Field(
        default_factory=list, max_length=32, description="Readings of the per-channel meters"
    )

    @model_validator(mode="after")
    def check_channels_unique(self) -> Self:  # sync: Pydantic validator
        numbers = [c.channel_no for c in self.channels]
        if len(numbers) != len(set(numbers)):
            raise ValueError("channel_no must be unique within a measurement")
        return self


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


class ChannelMeasurementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    node_id: uuid.UUID
    measured_at: datetime
    channel_no: int
    voltage_v: float
    current_a: float
    is_on: bool
