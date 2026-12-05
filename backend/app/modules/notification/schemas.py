import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.notification.enums import NotificationType


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    notification_id: uuid.UUID
    type: NotificationType
    message: str
    is_read: bool
    created_at: datetime


class MarkAllReadResponse(BaseModel):
    updated: int
