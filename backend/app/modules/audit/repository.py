import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.audit.models import AuditLog


class AuditRepository(BaseRepository[AuditLog]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AuditLog, session)

    async def search(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        action: str | None,
        entity_type: str | None,
        start: datetime | None,
        end: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[AuditLog], int]:
        stmt = select(AuditLog)
        filters: list[Any] = []
        if actor_user_id is not None:
            filters.append(AuditLog.actor_user_id == actor_user_id)
        if action is not None:
            filters.append(AuditLog.action == action)
        if entity_type is not None:
            filters.append(AuditLog.entity_type == entity_type)
        if start is not None:
            filters.append(AuditLog.created_at >= start)
        if end is not None:
            filters.append(AuditLog.created_at < end)
        stmt = stmt.where(*filters).order_by(AuditLog.created_at.desc())
        return await self.paginate(stmt, offset=offset, limit=limit)
