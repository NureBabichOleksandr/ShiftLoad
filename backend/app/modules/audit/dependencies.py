from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.audit.repository import AuditRepository
from app.modules.audit.service import AuditService


async def get_audit_repository(session: SessionDep) -> AuditRepository:
    return AuditRepository(session)


async def get_audit_service(
    audit_repo: Annotated[AuditRepository, Depends(get_audit_repository)],
) -> AuditService:
    return AuditService(audit_repo)
