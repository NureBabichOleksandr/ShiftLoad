import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog
from app.modules.device.models import Device
from app.modules.health.schemas import SystemStats
from app.modules.node.models import Node
from app.modules.planning.enums import PlanStatus
from app.modules.planning.models import Plan
from app.modules.site.models import Site
from app.modules.telemetry.models import Measurement
from app.modules.user.models import User

logger = logging.getLogger("shiftload.health")

# a node that sent nothing for this long is considered offline
NODE_ONLINE_WINDOW = timedelta(minutes=5)


class HealthService:
    """Application state for monitoring. A module without tables of its own."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def database_ok(self) -> bool:
        try:
            await self.session.execute(text("SELECT 1"))
        except SQLAlchemyError, OSError:  # OSError: asyncpg does not wrap a failed TCP connection
            logger.warning("database health check failed", exc_info=True)
            # otherwise the commit in get_session fails again and 500 is returned instead of 503
            await self.session.rollback()
            return False
        return True

    async def stats(self) -> SystemStats:
        now = datetime.now(UTC)
        day_ago = now - timedelta(hours=24)
        online_since = now - NODE_ONLINE_WINDOW

        async def count(stmt_from: type, *where: object) -> int:
            stmt = select(func.count()).select_from(stmt_from)
            if where:
                stmt = stmt.where(*where)  # type: ignore[arg-type]
            return await self.session.scalar(stmt) or 0

        nodes_total = await count(Node)
        nodes_online = await count(Node, Node.last_seen_at >= online_since)
        return SystemStats(
            users_total=await count(User),
            users_blocked=await count(User, User.is_active.is_(False)),
            sites=await count(Site),
            nodes_total=nodes_total,
            nodes_online=nodes_online,
            nodes_offline=nodes_total - nodes_online,
            devices=await count(Device),
            measurements_24h=await count(Measurement, Measurement.measured_at >= day_ago),
            plans_accepted=await count(Plan, Plan.status == PlanStatus.ACCEPTED),
            audit_events_24h=await count(AuditLog, AuditLog.created_at >= day_ago),
        )
