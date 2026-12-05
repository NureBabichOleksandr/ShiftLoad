import uuid
from collections.abc import Sequence

from app.core.exceptions import NotFoundException
from app.core.schemas import PageParams
from app.modules.site.service import SiteService
from app.modules.storage.models import Storage
from app.modules.storage.repository import StorageRepository
from app.modules.storage.schemas import StorageCreate, StorageUpdate


class StorageService:
    """Storages of a site: capacity, reserve and power limit. Only the owner changes them."""

    def __init__(self, storage_repo: StorageRepository, site_service: SiteService) -> None:
        self.storage_repo = storage_repo
        self.site_service = site_service

    async def create(self, user_id: uuid.UUID, data: StorageCreate) -> Storage:
        await self.site_service.require_access(user_id, data.site_id, owner=True)
        return await self.storage_repo.create(**data.model_dump())

    async def list_for_site(
        self, user_id: uuid.UUID, site_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Storage], int]:
        await self.site_service.require_access(user_id, site_id)
        return await self.storage_repo.list_for_site(
            site_id, offset=params.offset, limit=params.limit
        )

    async def get(
        self, user_id: uuid.UUID, storage_id: uuid.UUID, *, owner: bool = False
    ) -> Storage:
        storage = await self.storage_repo.get_by_id(storage_id)
        if storage is None:
            raise NotFoundException("Storage not found")
        await self.site_service.require_access(user_id, storage.site_id, owner=owner)
        return storage

    async def update(
        self, user_id: uuid.UUID, storage_id: uuid.UUID, data: StorageUpdate
    ) -> Storage:
        storage = await self.get(user_id, storage_id, owner=True)
        return await self.storage_repo.update(storage, **data.model_dump(exclude_unset=True))

    async def delete(self, user_id: uuid.UUID, storage_id: uuid.UUID) -> None:
        storage = await self.get(user_id, storage_id, owner=True)
        await self.storage_repo.delete(storage)
