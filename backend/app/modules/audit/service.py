import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.core.schemas import PageParams
from app.modules.audit.enums import AuditAction
from app.modules.audit.models import AuditLog
from app.modules.audit.repository import AuditRepository


class AuditService:
    def __init__(self, audit_repo: AuditRepository) -> None:
        self.audit_repo = audit_repo

    async def record(
        self,
        action: AuditAction,
        *,
        actor_user_id: uuid.UUID | None,
        entity_type: str,
        entity_id: uuid.UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        await self.audit_repo.create(
            action=action.value,
            actor_user_id=actor_user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )

    async def search(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        action: str | None,
        entity_type: str | None,
        start: datetime | None,
        end: datetime | None,
        params: PageParams,
    ) -> tuple[Sequence[AuditLog], int]:
        return await self.audit_repo.search(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            start=start,
            end=end,
            offset=params.offset,
            limit=params.limit,
        )
