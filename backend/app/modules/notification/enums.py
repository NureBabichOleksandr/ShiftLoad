from enum import StrEnum


class NotificationType(StrEnum):
    FAULT = "fault"
    LIMIT_VIOLATION = "limit_violation"
    SCHEDULE_REJECTED = "schedule_rejected"
    CONNECTION_LOST = "connection_lost"
    PLAN_READY = "plan_ready"
