from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import SessionDep
from app.core.exceptions import UnauthorizedException
from app.modules.site.repository import UserSiteRepository
from app.modules.user.models import User
from app.modules.user.repository import UserRepository
from app.modules.user.service import UsersService

_bearer = HTTPBearer(auto_error=False, description="JWT access token from POST /users/login")


async def get_user_repository(session: SessionDep) -> UserRepository:
    return UserRepository(session)


async def get_users_service(
    session: SessionDep,
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> UsersService:
    # use the site repository directly: site.dependencies imports user.dependencies (cycle)
    return UsersService(user_repo, UserSiteRepository(session))


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    service: Annotated[UsersService, Depends(get_users_service)],
) -> User:
    if credentials is None:
        raise UnauthorizedException()
    return await service.get_user_by_token(credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]
