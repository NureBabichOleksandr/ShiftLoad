import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.node.enums import NodeStatus
from app.modules.node.models import Node


class NodeRepository(BaseRepository[Node]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Node, session)

    async def get_by_serial(self, serial_number: str) -> Node | None:
        return await self.session.scalar(
            select(Node).where(Node.serial_number == serial_number.strip())
        )

    async def get_by_key_hash(self, api_key_hash: str) -> Node | None:
        return await self.session.scalar(select(Node).where(Node.api_key_hash == api_key_hash))

    async def list_all(
        self, *, status: NodeStatus | None, offset: int, limit: int
    ) -> tuple[Sequence[Node], int]:
        stmt = select(Node).order_by(Node.serial_number)
        if status is not None:
            stmt = stmt.where(Node.status == status)
        return await self.paginate(stmt, offset=offset, limit=limit)

    async def list_for_site(
        self, site_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Node], int]:
        stmt = select(Node).where(Node.site_id == site_id).order_by(Node.serial_number)
        return await self.paginate(stmt, offset=offset, limit=limit)
