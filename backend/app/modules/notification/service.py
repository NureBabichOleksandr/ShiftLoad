import uuid
from collections.abc import Sequence

from app.core.exceptions import NotFoundException
from app.core.schemas import PageParams
from app.modules.notification.enums import NotificationType
from app.modules.notification.models import Notification
from app.modules.notification.repository import NotificationRepository


class NotificationService:
    """User notifications (MF-9). Created by other modules through notify()."""

    def __init__(self, notification_repo: NotificationRepository) -> None:
        self.notification_repo = notification_repo

    async def notify(
        self, user_ids: Sequence[uuid.UUID], type_: NotificationType, message: str
    ) -> None:
        if user_ids:
            await self.notification_repo.create_many(user_ids, type_, message)

    async def list_own(
        self, user_id: uuid.UUID, *, unread_only: bool, params: PageParams
    ) -> tuple[Sequence[Notification], int]:
        return await self.notification_repo.list_for_user(
            user_id, unread_only=unread_only, offset=params.offset, limit=params.limit
        )

    async def mark_read(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> Notification:
        notification = await self._get_own(user_id, notification_id)
        return await self.notification_repo.update(notification, is_read=True)

    async def mark_all_read(self, user_id: uuid.UUID) -> int:
        return await self.notification_repo.mark_all_read(user_id)

    async def delete(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> None:
        notification = await self._get_own(user_id, notification_id)
        await self.notification_repo.delete(notification)

    async def _get_own(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> Notification:
        notification = await self.notification_repo.get_by_id(notification_id)
        # someone else's notification gives the same 404: its existence is not disclosed
        if notification is None or notification.user_id != user_id:
            raise NotFoundException("Notification not found")
        return notification
