from enum import StrEnum


class PlanStrategy(StrEnum):
    BASELINE = "baseline"
    SELF_CONSUMPTION = "self_consumption"
    TARIFF = "tariff"


class PlanStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"


class SlotState(StrEnum):
    ON = "on"
    OFF = "off"


class SlotReason(StrEnum):
    SURPLUS = "surplus"
    CHEAP_TARIFF = "cheap_tariff"
    WINDOW_REQUIRED = "window_required"
    PRIORITY = "priority"
