import logging
import uuid

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.site.repository import UserSiteRepository
from app.modules.user.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    InvalidTokenError,
    SoleSiteOwnerError,
    WrongCurrentPasswordError,
)
from app.modules.user.models import User
from app.modules.user.repository import UserRepository
from app.modules.user.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    UserCreate,
    UserUpdate,
)

logger = logging.getLogger("shiftload.users")


class UsersService:
    def __init__(self, user_repo: UserRepository, member_repo: UserSiteRepository) -> None:
        self.user_repo = user_repo
        self.member_repo = member_repo

    async def register(self, data: UserCreate) -> User:
        if await self.user_repo.get_by_email(data.email) is not None:
            raise EmailAlreadyRegisteredError()
        user = await self.user_repo.create_user(
            email=data.email,
            password_hash=await hash_password(data.password),
            name=data.name,
        )
        logger.info("user registered", extra={"user_id": str(user.user_id)})
        return user

    async def login(self, data: LoginRequest) -> tuple[str, int]:
        user = await self.user_repo.get_by_email(data.email)
        if user is None or not await verify_password(data.password, user.password_hash):
            raise InvalidCredentialsError()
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
