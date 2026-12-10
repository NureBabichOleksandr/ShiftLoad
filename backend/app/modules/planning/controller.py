"""Rule controller (AD-7): a deterministic, pure function of
(forecast, devices, tariff zones, strategy) -> plan draft.

Nothing here touches the database or the clock, so the same input always gives the same plan.
The service loads the data, calls `build_plan` and stores the result.

Model of one hour h of the horizon:
  * generation(h) and demand(h) come from the forecast; demand is the uncontrolled base load,
    the devices of the plan are added on top of it;
  * a device may be ON only inside its time window (site local time); outside it is OFF;
  * priority 1 devices are critical: they run in their whole window under every strategy
    (the storage reserve is never spent on deferrable loads);
  * the other devices are deferrable and are switched ON where the strategy says it is good:
      - baseline: no planning, every device is ON in its window (reference for comparison);
      - self_consumption: ON while PV surplus remains, devices taken in priority order;
      - tariff: ON in the hours whose price is not above the daily average price.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.modules.planning.enums import PlanStrategy, SlotReason, SlotState

HOUR = timedelta(hours=1)
CRITICAL_PRIORITY = 1
MONEY = Decimal("0.0001")
ENERGY = Decimal("0.01")


@dataclass(frozen=True)
class HourInput:
    hour_start: datetime
    demand_wh: Decimal
    generation_wh: Decimal


@dataclass(frozen=True)
class DeviceInput:
    device_id: uuid.UUID
    power_w: Decimal
    priority: int
    window_start: time | None
    window_end: time | None


@dataclass(frozen=True)
class ZoneInput:
    start: time
    end: time
    price_per_kwh: Decimal


@dataclass(frozen=True)
class SlotDraft:
    device_id: uuid.UUID
    start_at: datetime
    end_at: datetime
    state: SlotState
    reason: SlotReason


@dataclass
class PlanDraft:
    strategy: PlanStrategy
    slots: list[SlotDraft] = field(default_factory=list)
    self_consumption_wh: Decimal = Decimal(0)
    grid_import_wh: Decimal = Decimal(0)
    cost: Decimal = Decimal(0)


async def in_interval(moment: time, start: time | None, end: time | None) -> bool:
    """Half-open [start, end); an interval over midnight (start > end) is supported."""
    if start is None or end is None:
        return True
    if start < end:
        return start <= moment < end
    return moment >= start or moment < end


async def price_at(moment: time, zones: list[ZoneInput]) -> Decimal:
    for zone in zones:
        if await in_interval(moment, zone.start, zone.end):
            return zone.price_per_kwh
    return Decimal(0)


async def build_plan(
    strategy: PlanStrategy,
    hours: list[HourInput],
    devices: list[DeviceInput],
    zones: list[ZoneInput],
    tz: ZoneInfo,
) -> PlanDraft:
    hours = sorted(hours, key=lambda h: h.hour_start)
    local = [h.hour_start.astimezone(tz).time() for h in hours]
    prices = [await price_at(t, zones) for t in local]
    average_price = sum(prices, Decimal(0)) / len(prices) if prices else Decimal(0)
    # the most important devices are served first
    ordered = sorted(devices, key=lambda d: (d.priority, str(d.device_id)))

    # state[(device, hour index)] = (state, reason)
    decisions: dict[tuple[uuid.UUID, int], tuple[SlotState, SlotReason]] = {}
    controlled_wh = [Decimal(0)] * len(hours)

    for i, hour in enumerate(hours):
        surplus = max(hour.generation_wh - hour.demand_wh, Decimal(0))
        for device in ordered:
            allowed = await in_interval(local[i], device.window_start, device.window_end)
            state, reason = await _decide(
                strategy, device, allowed, surplus, prices[i], average_price
            )
            decisions[device.device_id, i] = (state, reason)
            if state == SlotState.ON:
                wh = device.power_w  # one hour at the declared power
                controlled_wh[i] += wh
                surplus = max(surplus - wh, Decimal(0))

    draft = PlanDraft(strategy=strategy)
    for i, hour in enumerate(hours):
        load = hour.demand_wh + controlled_wh[i]
        draft.self_consumption_wh += min(hour.generation_wh, load)
        grid = max(load - hour.generation_wh, Decimal(0))
        draft.grid_import_wh += grid
        draft.cost += grid / 1000 * prices[i]
    draft.self_consumption_wh = draft.self_consumption_wh.quantize(ENERGY)
    draft.grid_import_wh = draft.grid_import_wh.quantize(ENERGY)
    draft.cost = draft.cost.quantize(MONEY)
    draft.slots = await _merge_slots(ordered, hours, decisions)
    return draft


async def _decide(
    strategy: PlanStrategy,
    device: DeviceInput,
    allowed: bool,
    surplus: Decimal,
    price: Decimal,
    average_price: Decimal,
) -> tuple[SlotState, SlotReason]:
    if not allowed:
        return SlotState.OFF, SlotReason.WINDOW_REQUIRED
    if strategy == PlanStrategy.BASELINE:
        return SlotState.ON, SlotReason.WINDOW_REQUIRED
    if device.priority <= CRITICAL_PRIORITY:
        return SlotState.ON, SlotReason.PRIORITY
    if strategy == PlanStrategy.SELF_CONSUMPTION:
        if surplus >= device.power_w:
            return SlotState.ON, SlotReason.SURPLUS
        return SlotState.OFF, SlotReason.SURPLUS
    # tariff strategy
    if price <= average_price:
        return SlotState.ON, SlotReason.CHEAP_TARIFF
    return SlotState.OFF, SlotReason.CHEAP_TARIFF


async def _merge_slots(
    devices: list[DeviceInput],
    hours: list[HourInput],
    decisions: dict[tuple[uuid.UUID, int], tuple[SlotState, SlotReason]],
) -> list[SlotDraft]:
    """Neighbouring hours with the same state and reason become one slot."""
    slots: list[SlotDraft] = []
    for device in devices:
        last: SlotDraft | None = None
        for i, hour in enumerate(hours):
            state, reason = decisions[device.device_id, i]
            end = hour.hour_start + HOUR
            if (
                last is not None
                and last.state == state
                and last.reason == reason
                and last.end_at == hour.hour_start
            ):
                last = SlotDraft(device.device_id, last.start_at, end, state, reason)
                slots[-1] = last
            else:
                last = SlotDraft(device.device_id, hour.hour_start, end, state, reason)
                slots.append(last)
    return slots
