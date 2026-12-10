import logging
import uuid
from collections.abc import Sequence

from app.core.config import settings
from app.core.schemas import PageParams
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.audit.enums import AuditAction
from app.modules.audit.service import AuditService
from app.modules.site.repository import UserSiteRepository
from app.modules.user.enums import UserRole
from app.modules.user.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    InvalidTokenError,
    SelfModificationError,
    SoleSiteOwnerError,
    UserBlockedError,
    UserNotFoundError,
    WrongCurrentPasswordError,
)
from app.modules.user.models import User
from app.modules.user.repository import UserRepository, normalize_email
from app.modules.user.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    RoleUpdate,
    UserCreate,
    UserUpdate,
)

logger = logging.getLogger("shiftload.users")


class UsersService:
    def __init__(
        self,
        user_repo: UserRepository,
        member_repo: UserSiteRepository,
        audit_service: AuditService,
    ) -> None:
        self.user_repo = user_repo
        self.member_repo = member_repo
        self.audit_service = audit_service

    async def register(self, data: UserCreate) -> User:
        if await self.user_repo.get_by_email(data.email) is not None:
            raise EmailAlreadyRegisteredError()
        # the configured ADMIN_EMAIL bootstraps the first administrator
        is_admin = bool(settings.ADMIN_EMAIL) and (
            await normalize_email(data.email) == await normalize_email(settings.ADMIN_EMAIL or "")
        )
        user = await self.user_repo.create_user(
            email=data.email,
            password_hash=await hash_password(data.password),
            name=data.name,
            role=UserRole.ADMIN if is_admin else UserRole.USER,
        )
        await self.audit_service.record(
            AuditAction.USER_REGISTERED,
            actor_user_id=user.user_id,
            entity_type="user",
            entity_id=user.user_id,
            details={"role": user.role.value},
        )
        logger.info("user registered", extra={"user_id": str(user.user_id)})
        return user

    async def login(self, data: LoginRequest) -> tuple[str, int]:
        user = await self.user_repo.get_by_email(data.email)
        if user is None or not await verify_password(data.password, user.password_hash):
            raise InvalidCredentialsError()
        if not user.is_active:
            raise UserBlockedError()
        return await create_access_token(str(user.user_id))

    async def get_user_by_token(self, token: str) -> User:
        subject = await decode_access_token(token)
        if subject is None:
            raise InvalidTokenError()
        try:
            user_id = uuid.UUID(subject)
        except ValueError as exc:
            raise InvalidTokenError() from exc
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise InvalidTokenError()
        if not user.is_active:
            raise UserBlockedError()
        return user

    async def update_profile(self, user: User, data: UserUpdate) -> User:
        return await self.user_repo.update(user, **data.model_dump(exclude_unset=True))

    async def change_password(self, user: User, data: PasswordChangeRequest) -> None:
        if not await verify_password(data.current_password, user.password_hash):
            raise WrongCurrentPasswordError()
        await self.user_repo.update(user, password_hash=await hash_password(data.new_password))

    async def delete_account(self, user: User) -> None:
        """Forbidden while some site with other members has no second owner."""
        blocking: list[str] = []
        for site_id in await self.member_repo.list_owned_site_ids(user.user_id):
            if len(await self.member_repo.lock_owners(site_id)) > 1:
                continue
            if len(await self.member_repo.list_user_ids(site_id)) > 1:
                blocking.append(str(site_id))
        if blocking:
            raise SoleSiteOwnerError(extra={"site_ids": blocking})
        await self.user_repo.delete(user)

    async def list_users(
        self,
        *,
        role: UserRole | None,
        is_active: bool | None,
        query: str | None,
        params: PageParams,
    ) -> tuple[Sequence[User], int]:
        return await self.user_repo.search(
            role=role, is_active=is_active, query=query, offset=params.offset, limit=params.limit
        )

    async def get_user(self, user_id: uuid.UUID) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    async def set_role(self, admin: User, user_id: uuid.UUID, data: RoleUpdate) -> User:
        """Grant or revoke the administrator role; an admin cannot change their own role."""
        if admin.user_id == user_id:
            raise SelfModificationError()
        user = await self.get_user(user_id)
        previous = user.role
        user = await self.user_repo.update(user, role=data.role)
        await self.audit_service.record(
            AuditAction.USER_ROLE_CHANGED,
            actor_user_id=admin.user_id,
            entity_type="user",
            entity_id=user.user_id,
            details={"from": previous.value, "to": user.role.value},
        )
        return user

    async def set_active(self, admin: User, user_id: uuid.UUID, *, active: bool) -> User:
        """Block (active=False) or unblock a user; an admin cannot block themself."""
        if admin.user_id == user_id:
            raise SelfModificationError()
        user = await self.get_user(user_id)
        user = await self.user_repo.update(user, is_active=active)
        await self.audit_service.record(
            AuditAction.USER_UNBLOCKED if active else AuditAction.USER_BLOCKED,
            actor_user_id=admin.user_id,
            entity_type="user",
            entity_id=user.user_id,
        )
        return user
