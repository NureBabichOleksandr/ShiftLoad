import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.audit.dependencies import get_audit_service
from app.modules.audit.schemas import AuditRead
from app.modules.audit.service import AuditService
from app.modules.user.dependencies import CurrentAdmin, CurrentUser, get_users_service
from app.modules.user.enums import UserRole
from app.modules.user.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    RoleUpdate,
    TokenResponse,
    UserCreate,
    UserRead,
    UserUpdate,
)
from app.modules.user.service import UsersService

router = APIRouter(prefix="/users", tags=["users"])

Service = Annotated[UsersService, Depends(get_users_service)]


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user account",
)
async def register(data: UserCreate, service: Service) -> UserRead:
    return UserRead.model_validate(await service.register(data))


@router.post("/login", response_model=TokenResponse, summary="Log in and get an access token")
async def login(data: LoginRequest, service: Service) -> TokenResponse:
    token, expires_in = await service.login(data)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserRead, summary="Get my profile")
async def get_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.patch("/me", response_model=UserRead, summary="Update my profile")
async def update_me(data: UserUpdate, user: CurrentUser, service: Service) -> UserRead:
    return UserRead.model_validate(await service.update_profile(user, data))


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT, summary="Change my password")
async def change_password(data: PasswordChangeRequest, user: CurrentUser, service: Service) -> None:
    await service.change_password(user, data)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, summary="Delete my account")
async def delete_me(user: CurrentUser, service: Service) -> None:
    await service.delete_account(user)


# --- administration (UC-15, UC-17): every endpoint requires the administrator role ---


@router.get("", response_model=Page[UserRead], summary="List users (admin)")
async def list_users(
    admin: CurrentAdmin,
    service: Service,
    params: PageDep,
    role: Annotated[UserRole | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=100, description="Search in email and name")] = None,
) -> Page[UserRead]:
    items, total = await service.list_users(role=role, is_active=is_active, query=q, params=params)
    return await build_page(UserRead, items, total, params)


@router.get("/{user_id}", response_model=UserRead, summary="Get a user (admin)")
async def get_user(user_id: uuid.UUID, admin: CurrentAdmin, service: Service) -> UserRead:
    return UserRead.model_validate(await service.get_user(user_id))


@router.patch(
    "/{user_id}/role", response_model=UserRead, summary="Change the role of a user (admin)"
)
async def set_role(
    user_id: uuid.UUID, data: RoleUpdate, admin: CurrentAdmin, service: Service
) -> UserRead:
    return UserRead.model_validate(await service.set_role(admin, user_id, data))


@router.post("/{user_id}/block", response_model=UserRead, summary="Block a user (admin)")
async def block_user(user_id: uuid.UUID, admin: CurrentAdmin, service: Service) -> UserRead:
    return UserRead.model_validate(await service.set_active(admin, user_id, active=False))


@router.post("/{user_id}/unblock", response_model=UserRead, summary="Unblock a user (admin)")
async def unblock_user(user_id: uuid.UUID, admin: CurrentAdmin, service: Service) -> UserRead:
    return UserRead.model_validate(await service.set_active(admin, user_id, active=True))


# the audit module has no router of its own: reading the log needs the admin guard from this module
audit_router = APIRouter(prefix="/audit", tags=["audit"])


@audit_router.get("", response_model=Page[AuditRead], summary="Audit log (admin)")
async def list_audit(
    admin: CurrentAdmin,
    audit: Annotated[AuditService, Depends(get_audit_service)],
    params: PageDep,
    actor_user_id: Annotated[uuid.UUID | None, Query()] = None,
    action: Annotated[str | None, Query(max_length=50)] = None,
    entity_type: Annotated[str | None, Query(max_length=30)] = None,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
) -> Page[AuditRead]:
    items, total = await audit.search(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        start=start,
        end=end,
        params=params,
    )
    return await build_page(AuditRead, items, total, params)
