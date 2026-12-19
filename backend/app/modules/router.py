from fastapi import APIRouter

from app.modules.device.router import router as device_router
from app.modules.explanation.router import router as explanation_router
from app.modules.forecasting.router import router as forecasting_router
from app.modules.health.router import router as health_router
from app.modules.node.router import router as node_router
from app.modules.node_event.router import router as node_event_router
from app.modules.notification.router import router as notification_router
from app.modules.planning.router import router as planning_router
from app.modules.planning.router import schedule_router
from app.modules.site.router import router as site_router
from app.modules.storage.router import router as storage_router
from app.modules.tariff.router import router as tariff_router
from app.modules.telemetry.router import router as telemetry_router
from app.modules.user.router import audit_router
from app.modules.user.router import router as users_router

api_router = APIRouter(prefix="/api/v1")

# every new module is added here
for module_router in (
    health_router,
    users_router,
    audit_router,
    site_router,
    tariff_router,
    storage_router,
    node_router,
    node_event_router,
    device_router,
    telemetry_router,
    forecasting_router,
    planning_router,
    schedule_router,
    explanation_router,
    notification_router,
):
    api_router.include_router(module_router)
