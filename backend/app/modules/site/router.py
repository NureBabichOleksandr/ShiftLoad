import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.site.dependencies import get_site_service
from app.modules.site.schemas import (
    MemberCreate,
    MemberRead,
    MemberUpdate,
    SiteCreate,
    SiteRead,
    SiteUpdate,
)
from app.modules.site.service import SiteService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/sites", tags=["sites"])

Service = Annotated[SiteService, Depends(get_site_service)]


@router.post(
    "",
    response_model=SiteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a site (the creator becomes its owner)",
)
async def create_site(data: SiteCreate, user: CurrentUser, service: Service) -> SiteRead:
    return SiteRead.model_validate(await service.create(user.user_id, data))


@router.get("", response_model=Page[SiteRead], summary="List my sites")
async def list_sites(user: CurrentUser, service: Service, params: PageDep) -> Page[SiteRead]:
    items, total = await service.list_for_user(user.user_id, params)
    return await build_page(SiteRead, items, total, params)


@router.get("/{site_id}", response_model=SiteRead, summary="Get a site")
async def get_site(site_id: uuid.UUID, user: CurrentUser, service: Service) -> SiteRead:
    return SiteRead.model_validate(await service.get(user.user_id, site_id))


@router.patch("/{site_id}", response_model=SiteRead, summary="Update a site (owner)")
async def update_site(
    site_id: uuid.UUID, data: SiteUpdate, user: CurrentUser, service: Service
) -> SiteRead:
    return SiteRead.model_validate(await service.update(user.user_id, site_id, data))


@router.delete(
    "/{site_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a site (owner)"
)
async def delete_site(site_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, site_id)


@router.get("/{site_id}/members", response_model=list[MemberRead], summary="List site members")
async def list_members(site_id: uuid.UUID, user: CurrentUser, service: Service) -> list[MemberRead]:
    members = await service.list_members(user.user_id, site_id)
    return [MemberRead.model_validate(m) for m in members]


@router.post(
    "/{site_id}/members",
    response_model=MemberRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a member by e-mail (owner)",
)
async def add_member(
    site_id: uuid.UUID, data: MemberCreate, user: CurrentUser, service: Service
) -> MemberRead:
    return MemberRead.model_validate(await service.add_member(user.user_id, site_id, data))


@router.patch(
    "/{site_id}/members/{member_user_id}",
    response_model=MemberRead,
    summary="Change a member's role (owner)",
)
async def change_member_role(
    site_id: uuid.UUID,
    member_user_id: uuid.UUID,
    data: MemberUpdate,
    user: CurrentUser,
    service: Service,
) -> MemberRead:
    member = await service.change_role(user.user_id, site_id, member_user_id, data)
    return MemberRead.model_validate(member)


@router.delete(
    "/{site_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member (owner) or leave the site (self)",
)
async def remove_member(
    site_id: uuid.UUID, member_user_id: uuid.UUID, user: CurrentUser, service: Service
) -> None:
    await service.remove_member(user.user_id, site_id, member_user_id)
