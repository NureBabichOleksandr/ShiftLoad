from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.notification.repository import NotificationRepository
from app.modules.notification.service import NotificationService


async def get_notification_repository(session: SessionDep) -> NotificationRepository:
    return NotificationRepository(session)


async def get_notification_service(
    notification_repo: Annotated[NotificationRepository, Depends(get_notification_repository)],
) -> NotificationService:
    return NotificationService(notification_repo)
