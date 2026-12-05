from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.site.repository import SiteRepository, UserSiteRepository
from app.modules.site.service import SiteService
from app.modules.user.dependencies import get_user_repository
from app.modules.user.repository import UserRepository


async def get_site_repository(session: SessionDep) -> SiteRepository:
    return SiteRepository(session)


async def get_user_site_repository(session: SessionDep) -> UserSiteRepository:
    return UserSiteRepository(session)


async def get_site_service(
    site_repo: Annotated[SiteRepository, Depends(get_site_repository)],
    member_repo: Annotated[UserSiteRepository, Depends(get_user_site_repository)],
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> SiteService:
    return SiteService(site_repo, member_repo, user_repo)
