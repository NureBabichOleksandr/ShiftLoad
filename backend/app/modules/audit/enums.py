from enum import StrEnum


class AuditAction(StrEnum):
    USER_REGISTERED = "user.registered"
    USER_ROLE_CHANGED = "user.role_changed"
    USER_BLOCKED = "user.blocked"
    USER_UNBLOCKED = "user.unblocked"
    NODE_KEY_ROTATED = "node.key_rotated"
    NODE_KEY_REVOKED = "node.key_revoked"
    PLAN_GENERATED = "plan.generated"
    PLAN_ACCEPTED = "plan.accepted"
    PLAN_REJECTED = "plan.rejected"
