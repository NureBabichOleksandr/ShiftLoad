import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.storage.models import Storage


class StorageRepository(BaseRepository[Storage]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Storage, session)

    async def list_for_site(
        self, site_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Storage], int]:
        stmt = select(Storage).where(Storage.site_id == site_id).order_by(Storage.storage_id)
        return await self.paginate(stmt, offset=offset, limit=limit)
