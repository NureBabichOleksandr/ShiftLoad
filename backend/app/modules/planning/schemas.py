import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.modules.device.enums import SafeState
from app.modules.planning.enums import PlanStatus, PlanStrategy, SlotReason, SlotState

EnergyWh = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class PlanSlotIn(BaseModel):
    device_id: uuid.UUID
    start_at: AwareDatetime
    end_at: AwareDatetime
    state: SlotState
    reason: SlotReason

    @model_validator(mode="after")
    def check_interval(self) -> Self:  # sync: Pydantic validator
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be later than start_at")
        return self


class PlanCreate(BaseModel):
    """A 24-hour plan sent through the API together with a KPI snapshot.
    POST /plans/generate builds the same structure with the rule controller."""

    forecast_id: uuid.UUID
    strategy: PlanStrategy
    self_consumption_wh: EnergyWh
    grid_import_wh: EnergyWh
    cost: Decimal = Field(
        max_digits=12, decimal_places=4, description="In the currency of the site tariff"
    )
    slots: list[PlanSlotIn] = Field(default_factory=list, max_length=1000)


class PlanSlotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slot_id: uuid.UUID
    device_id: uuid.UUID
    start_at: datetime
    end_at: datetime
    state: SlotState
    reason: SlotReason


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    plan_id: uuid.UUID
    forecast_id: uuid.UUID
    strategy: PlanStrategy
    status: PlanStatus
    created_at: datetime
    accepted_at: datetime | None
    self_consumption_wh: Decimal
    grid_import_wh: Decimal
    cost: Decimal


class PlanDetail(PlanRead):
    slots: list[PlanSlotRead]


class ScheduleSlot(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start_at: datetime
    end_at: datetime
    state: SlotState
    reason: SlotReason


class DeviceSchedule(BaseModel):
    device_id: uuid.UUID
    channel_no: int
    declared_power_w: Decimal = Field(
        description="Declared power of the load; the node uses it to verify switching"
    )
    safe_state: SafeState = Field(
        description="State to fall back to when the schedule is unavailable"
    )
    slots: list[ScheduleSlot]


class NodeSchedule(BaseModel):
    """Schedule of all devices attached to the calling node, taken from the accepted plan."""

    node_id: uuid.UUID
    plan_id: uuid.UUID | None = Field(description="Accepted plan; null if there is none yet")
    accepted_at: datetime | None
    devices: list[DeviceSchedule]


class PlanGenerate(BaseModel):
    """Ask the rule controller to build a plan for a forecast."""

    forecast_id: uuid.UUID
    strategy: PlanStrategy | None = Field(
        default=None, description="Omit to use the strategy configured for the site"
    )


class StrategyResult(BaseModel):
    strategy: PlanStrategy
    self_consumption_wh: Decimal
    grid_import_wh: Decimal
    cost: Decimal
    grid_import_saved_wh: Decimal = Field(description="Against the baseline (no planning)")
    cost_saved: Decimal = Field(description="Against the baseline (no planning)")


class PlanComparison(BaseModel):
    """What each strategy would give on one forecast; nothing is stored."""

    forecast_id: uuid.UUID
    results: list[StrategyResult]
