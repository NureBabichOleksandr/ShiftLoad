from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.site.dependencies import get_site_service
from app.modules.site.service import SiteService
from app.modules.storage.repository import StorageRepository
from app.modules.storage.service import StorageService


async def get_storage_repository(session: SessionDep) -> StorageRepository:
    return StorageRepository(session)


async def get_storage_service(
    storage_repo: Annotated[StorageRepository, Depends(get_storage_repository)],
    site_service: Annotated[SiteService, Depends(get_site_service)],
) -> StorageService:
    return StorageService(storage_repo, site_service)
