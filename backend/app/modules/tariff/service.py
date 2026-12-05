import uuid
from collections.abc import Sequence
from datetime import time

from app.core.schemas import PageParams
from app.modules.site.service import SiteService
from app.modules.tariff.exceptions import (
    EmptyTariffZoneError,
    TariffNotFoundError,
    TariffOverlapError,
)
from app.modules.tariff.models import Tariff
from app.modules.tariff.repository import TariffRepository
from app.modules.tariff.schemas import TariffCreate, TariffUpdate

MINUTES_PER_DAY = 24 * 60


async def zone_segments(start: time, end: time) -> list[tuple[int, int]]:
    """Zone as half-open minute-of-day intervals [s, e); a zone over midnight is split in two."""
    s, e = start.hour * 60 + start.minute, end.hour * 60 + end.minute
    return [(s, e)] if s < e else [(s, MINUTES_PER_DAY), (0, e)]


async def zones_overlap(a: tuple[time, time], b: tuple[time, time]) -> bool:
    # segments are computed before the generator: await inside a generator expression
    # makes it an async generator, which any() does not accept
    a_segments, b_segments = await zone_segments(*a), await zone_segments(*b)
    return any(a_s < b_e and b_s < a_e for a_s, a_e in a_segments for b_s, b_e in b_segments)


class TariffService:
    """Tariff zones of a site (LE-9). Only the owner changes them; all members read them."""

    def __init__(self, tariff_repo: TariffRepository, site_service: SiteService) -> None:
        self.tariff_repo = tariff_repo
        self.site_service = site_service

    async def create(self, user_id: uuid.UUID, data: TariffCreate) -> Tariff:
        await self.site_service.require_access(user_id, data.site_id, owner=True)
        await self._ensure_no_overlap(data.site_id, (data.start_time, data.end_time))
        return await self.tariff_repo.create(**data.model_dump())

    async def list_for_site(
        self, user_id: uuid.UUID, site_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Tariff], int]:
        await self.site_service.require_access(user_id, site_id)
        return await self.tariff_repo.list_for_site(
            site_id, offset=params.offset, limit=params.limit
        )

    async def get(self, user_id: uuid.UUID, tariff_id: uuid.UUID, *, owner: bool = False) -> Tariff:
        tariff = await self.tariff_repo.get_by_id(tariff_id)
        if tariff is None:
            raise TariffNotFoundError()
        await self.site_service.require_access(user_id, tariff.site_id, owner=owner)
        return tariff

    async def update(self, user_id: uuid.UUID, tariff_id: uuid.UUID, data: TariffUpdate) -> Tariff:
        tariff = await self.get(user_id, tariff_id, owner=True)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        start = changes.get("start_time", tariff.start_time)
        end = changes.get("end_time", tariff.end_time)
        if start == end:
            raise EmptyTariffZoneError()
        if "start_time" in changes or "end_time" in changes:
            await self._ensure_no_overlap(tariff.site_id, (start, end), exclude=tariff.tariff_id)
        return await self.tariff_repo.update(tariff, **changes)

    async def delete(self, user_id: uuid.UUID, tariff_id: uuid.UUID) -> None:
        tariff = await self.get(user_id, tariff_id, owner=True)
        await self.tariff_repo.delete(tariff)

    async def _ensure_no_overlap(
        self,
        site_id: uuid.UUID,
        zone: tuple[time, time],
        *,
        exclude: uuid.UUID | None = None,
    ) -> None:
        for other in await self.tariff_repo.lock_all_for_site(site_id):
            if other.tariff_id == exclude:
                continue
            if await zones_overlap(zone, (other.start_time, other.end_time)):
                raise TariffOverlapError(extra={"conflicting_tariff_id": str(other.tariff_id)})
