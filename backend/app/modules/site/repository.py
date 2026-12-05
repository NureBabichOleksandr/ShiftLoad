import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.site.enums import MemberRole
from app.modules.site.models import Site, UserSite


class SiteRepository(BaseRepository[Site]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Site, session)

    async def list_for_user(
        self, user_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Site], int]:
        stmt = (
            select(Site)
            .join(UserSite, UserSite.site_id == Site.site_id)
            .where(UserSite.user_id == user_id)
            .order_by(Site.created_at.desc())
        )
        return await self.paginate(stmt, offset=offset, limit=limit)

    async def lock(self, site_id: uuid.UUID) -> Site | None:
        """SELECT ... FOR UPDATE of the site row: serializes state changes within the site."""
        return await self.session.scalar(
            select(Site).where(Site.site_id == site_id).with_for_update()
        )


class UserSiteRepository(BaseRepository[UserSite]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(UserSite, session)

    async def get(self, user_id: uuid.UUID, site_id: uuid.UUID) -> UserSite | None:
        return await self.session.get(UserSite, (user_id, site_id))

    async def list_for_site(self, site_id: uuid.UUID) -> Sequence[UserSite]:
        result = await self.session.execute(
            select(UserSite).where(UserSite.site_id == site_id).order_by(UserSite.granted_at)
        )
        return result.scalars().all()

    async def list_owned_site_ids(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self.session.execute(
            select(UserSite.site_id)
            .where(UserSite.user_id == user_id, UserSite.role == MemberRole.OWNER)
            .order_by(UserSite.site_id)
        )
        return list(result.scalars().all())

    async def list_user_ids(self, site_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self.session.execute(
            select(UserSite.user_id).where(UserSite.site_id == site_id)
        )
        return list(result.scalars().all())

    async def lock_owners(self, site_id: uuid.UUID) -> Sequence[UserSite]:
        result = await self.session.execute(
            select(UserSite)
            .where(UserSite.site_id == site_id, UserSite.role == MemberRole.OWNER)
            .order_by(UserSite.user_id)
            .with_for_update()
        )
        return result.scalars().all()
