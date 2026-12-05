import uuid
from datetime import time
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.device.enums import SafeState

Power = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Priority = Annotated[int, Field(ge=1, le=5, description="1 is the most important")]
Channel = Annotated[int, Field(ge=0, le=32767)]


class DeviceCreate(BaseModel):
    """Flexible load of a site (one LED channel on the test stand)."""

    site_id: uuid.UUID
    name: str = Field(min_length=1, max_length=100)
    declared_power_w: Power
    priority: Priority
    node_id: uuid.UUID | None = Field(default=None, description="Node that switches the load")
    channel_no: Channel | None = None
    window_start: time | None = Field(default=None, description="Allowed window, local time")
    window_end: time | None = None
    safe_state: SafeState = SafeState.OFF

    @model_validator(mode="after")
    def check_pairs(self) -> Self:  # sync: Pydantic validator
        if (self.node_id is None) != (self.channel_no is None):
            raise ValueError("node_id and channel_no must be set together")
        if (self.window_start is None) != (self.window_end is None):
            raise ValueError("window_start and window_end must be set together")
        if self.window_start is not None and self.window_start == self.window_end:
            raise ValueError("window_end must differ from window_start")
        return self


class DeviceUpdate(BaseModel):
    """node_id/channel_no and window_* can be cleared with an explicit null (in pairs)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    declared_power_w: Power | None = None
    priority: Priority | None = None
    node_id: uuid.UUID | None = None
    channel_no: Channel | None = None
    window_start: time | None = None
    window_end: time | None = None
    safe_state: SafeState | None = None


class DeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: uuid.UUID
    site_id: uuid.UUID
    node_id: uuid.UUID | None
    channel_no: int | None
    name: str
    declared_power_w: Decimal
    priority: int
    window_start: time | None
    window_end: time | None
    safe_state: SafeState
