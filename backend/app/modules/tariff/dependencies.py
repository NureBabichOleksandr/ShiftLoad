from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.site.dependencies import get_site_service
from app.modules.site.service import SiteService
from app.modules.tariff.repository import TariffRepository
from app.modules.tariff.service import TariffService


async def get_tariff_repository(session: SessionDep) -> TariffRepository:
    return TariffRepository(session)


async def get_tariff_service(
    tariff_repo: Annotated[TariffRepository, Depends(get_tariff_repository)],
    site_service: Annotated[SiteService, Depends(get_site_service)],
) -> TariffService:
    return TariffService(tariff_repo, site_service)
