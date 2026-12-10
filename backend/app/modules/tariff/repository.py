import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.tariff.models import Tariff


class TariffRepository(BaseRepository[Tariff]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Tariff, session)

    async def list_for_site(
        self, site_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Tariff], int]:
        stmt = select(Tariff).where(Tariff.site_id == site_id).order_by(Tariff.start_time)
        return await self.paginate(stmt, offset=offset, limit=limit)

    async def list_all_for_site(self, site_id: uuid.UUID) -> Sequence[Tariff]:
        result = await self.session.execute(
            select(Tariff).where(Tariff.site_id == site_id).order_by(Tariff.start_time)
        )
        return result.scalars().all()

    async def lock_all_for_site(self, site_id: uuid.UUID) -> Sequence[Tariff]:
        result = await self.session.execute(
            select(Tariff)
            .where(Tariff.site_id == site_id)
            .order_by(Tariff.tariff_id)
            .with_for_update()
        )
        return result.scalars().all()
