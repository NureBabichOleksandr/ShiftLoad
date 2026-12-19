from enum import StrEnum


class NodeEventKind(StrEnum):
    BOOT = "boot"
    SCHEDULE_APPLIED = "schedule_applied"
    SCHEDULE_REJECTED = "schedule_rejected"
    SCHEDULE_EXPIRED = "schedule_expired"
    SWITCH_VERIFIED = "switch_verified"
    SWITCH_FAILED = "switch_failed"
    LIMIT_TRIPPED = "limit_tripped"
    LIMIT_CLEARED = "limit_cleared"
    CONFIG_CHANGED = "config_changed"
