from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.device.dependencies import get_device_repository
from app.modules.device.repository import DeviceRepository
from app.modules.forecasting.dependencies import get_forecasting_service
from app.modules.forecasting.service import ForecastingService
from app.modules.notification.dependencies import get_notification_service
from app.modules.notification.service import NotificationService
from app.modules.planning.repository import PlanRepository
from app.modules.planning.service import PlanningService
from app.modules.site.dependencies import get_site_service
from app.modules.site.service import SiteService


async def get_plan_repository(session: SessionDep) -> PlanRepository:
    return PlanRepository(session)


async def get_planning_service(
    plan_repo: Annotated[PlanRepository, Depends(get_plan_repository)],
    device_repo: Annotated[DeviceRepository, Depends(get_device_repository)],
    forecasting_service: Annotated[ForecastingService, Depends(get_forecasting_service)],
    site_service: Annotated[SiteService, Depends(get_site_service)],
    notification_service: Annotated[NotificationService, Depends(get_notification_service)],
) -> PlanningService:
    return PlanningService(
        plan_repo, device_repo, forecasting_service, site_service, notification_service
    )
