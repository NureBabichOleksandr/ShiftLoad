from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.modules.health.dependencies import get_health_service
from app.modules.health.schemas import HealthResponse, SystemStats
from app.modules.health.service import HealthService
from app.modules.user.dependencies import CurrentAdmin

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse, summary="Liveness and database check")
async def health(
    response: Response, service: Annotated[HealthService, Depends(get_health_service)]
) -> HealthResponse:
    if await service.database_ok():
        return HealthResponse(status="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="degraded", database="unavailable")


@router.get("/stats", response_model=SystemStats, summary="Usage and activity statistics (admin)")
async def stats(
    admin: CurrentAdmin, service: Annotated[HealthService, Depends(get_health_service)]
) -> SystemStats:
    return await service.stats()
