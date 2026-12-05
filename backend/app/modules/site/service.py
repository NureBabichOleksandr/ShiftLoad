import logging
import uuid
from collections.abc import Sequence

from app.core.exceptions import NotFoundException
from app.core.schemas import PageParams
from app.modules.site.enums import MemberRole
from app.modules.site.exceptions import (
    AlreadyMemberError,
    LastOwnerError,
    MemberNotFoundError,
    OwnerRequiredError,
    SiteNotFoundError,
)
from app.modules.site.models import Site, UserSite
from app.modules.site.repository import SiteRepository, UserSiteRepository
from app.modules.site.schemas import MemberCreate, MemberUpdate, SiteCreate, SiteUpdate
from app.modules.user.repository import UserRepository

logger = logging.getLogger("shiftload.site")


class SiteService:
    """Sites (microgrids) and access to them.

    require_access is the single access check for a site; it is used by all modules
    whose data belongs to a site (tariffs, storages, nodes, devices, forecasts, plans).
    """

    def __init__(
        self,
        site_repo: SiteRepository,
        member_repo: UserSiteRepository,
        user_repo: UserRepository,
    ) -> None:
        self.site_repo = site_repo
        self.member_repo = member_repo
        self.user_repo = user_repo

    async def require_access(
        self, user_id: uuid.UUID, site_id: uuid.UUID, *, owner: bool = False
    ) -> Site:
        site = await self.site_repo.get_by_id(site_id)
        membership = await self.member_repo.get(user_id, site_id) if site else None
        if site is None or membership is None:
            raise SiteNotFoundError()
        if owner and membership.role != MemberRole.OWNER:
            raise OwnerRequiredError()
        return site

    async def lock_site(self, site_id: uuid.UUID) -> None:
        if await self.site_repo.lock(site_id) is None:
            raise SiteNotFoundError()

    async def member_ids(self, site_id: uuid.UUID) -> list[uuid.UUID]:
        return await self.member_repo.list_user_ids(site_id)

    async def create(self, user_id: uuid.UUID, data: SiteCreate) -> Site:
        site = await self.site_repo.create(**data.model_dump())
        await self.member_repo.create(user_id=user_id, site_id=site.site_id, role=MemberRole.OWNER)
        logger.info("site created", extra={"site_id": str(site.site_id)})
        return site

    async def list_for_user(
        self, user_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Site], int]:
        return await self.site_repo.list_for_user(user_id, offset=params.offset, limit=params.limit)

    async def get(self, user_id: uuid.UUID, site_id: uuid.UUID) -> Site:
        return await self.require_access(user_id, site_id)

    async def update(self, user_id: uuid.UUID, site_id: uuid.UUID, data: SiteUpdate) -> Site:
        site = await self.require_access(user_id, site_id, owner=True)
        return await self.site_repo.update(site, **data.model_dump(exclude_unset=True))

    async def delete(self, user_id: uuid.UUID, site_id: uuid.UUID) -> None:
        site = await self.require_access(user_id, site_id, owner=True)
        # tariffs, storages, devices, forecasts, plans: ON DELETE CASCADE;
        # nodes are unbound (ON DELETE SET NULL)
        await self.site_repo.delete(site)

    async def list_members(self, user_id: uuid.UUID, site_id: uuid.UUID) -> Sequence[UserSite]:
        await self.require_access(user_id, site_id)
        return await self.member_repo.list_for_site(site_id)

    async def add_member(
        self, user_id: uuid.UUID, site_id: uuid.UUID, data: MemberCreate
    ) -> UserSite:
        await self.require_access(user_id, site_id, owner=True)
        user = await self.user_repo.get_by_email(data.email)
        if user is None:
            raise NotFoundException("User with this email not found")
        if await self.member_repo.get(user.user_id, site_id) is not None:
            raise AlreadyMemberError()
        return await self.member_repo.create(user_id=user.user_id, site_id=site_id, role=data.role)

    async def change_role(
        self,
        user_id: uuid.UUID,
        site_id: uuid.UUID,
        member_user_id: uuid.UUID,
        data: MemberUpdate,
    ) -> UserSite:
        await self.require_access(user_id, site_id, owner=True)
        member = await self._get_member(member_user_id, site_id)
        if member.role == MemberRole.OWNER and data.role != MemberRole.OWNER:
            await self._ensure_another_owner(site_id)
        return await self.member_repo.update(member, role=data.role)

    async def remove_member(
        self, user_id: uuid.UUID, site_id: uuid.UUID, member_user_id: uuid.UUID
    ) -> None:
        # a member may leave on their own; only an owner can remove someone else
        await self.require_access(user_id, site_id, owner=member_user_id != user_id)
        member = await self._get_member(member_user_id, site_id)
        if member.role == MemberRole.OWNER:
            await self._ensure_another_owner(site_id)
        await self.member_repo.delete(member)

    async def _get_member(self, member_user_id: uuid.UUID, site_id: uuid.UUID) -> UserSite:
        member = await self.member_repo.get(member_user_id, site_id)
        if member is None:
            raise MemberNotFoundError()
        return member

    async def _ensure_another_owner(self, site_id: uuid.UUID) -> None:
        if len(await self.member_repo.lock_owners(site_id)) <= 1:
            raise LastOwnerError()
