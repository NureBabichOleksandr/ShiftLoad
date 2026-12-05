import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.notification.dependencies import get_notification_service
from app.modules.notification.schemas import MarkAllReadResponse, NotificationRead
from app.modules.notification.service import NotificationService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/notifications", tags=["notifications"])

Service = Annotated[NotificationService, Depends(get_notification_service)]


@router.get("", response_model=Page[NotificationRead], summary="List my notifications")
async def list_notifications(
    user: CurrentUser,
    service: Service,
    params: PageDep,
    unread_only: Annotated[bool, Query()] = False,
) -> Page[NotificationRead]:
    items, total = await service.list_own(user.user_id, unread_only=unread_only, params=params)
    return await build_page(NotificationRead, items, total, params)


@router.post(
    "/read-all", response_model=MarkAllReadResponse, summary="Mark all my notifications read"
)
async def mark_all_read(user: CurrentUser, service: Service) -> MarkAllReadResponse:
    return MarkAllReadResponse(updated=await service.mark_all_read(user.user_id))


@router.post(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark a notification read",
)
async def mark_read(
    notification_id: uuid.UUID, user: CurrentUser, service: Service
) -> NotificationRead:
    return NotificationRead.model_validate(await service.mark_read(user.user_id, notification_id))


@router.delete(
    "/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a notification",
)
async def delete_notification(
    notification_id: uuid.UUID, user: CurrentUser, service: Service
) -> None:
    await service.delete(user.user_id, notification_id)
