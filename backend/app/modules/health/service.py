import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("shiftload.health")


class HealthService:
    """Application state for monitoring (MF-12). A module without tables of its own."""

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
