import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.explanation.models import Explanation


class ExplanationRepository(BaseRepository[Explanation]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Explanation, session)

    async def list_for_plan(self, plan_id: uuid.UUID) -> Sequence[Explanation]:
        result = await self.session.execute(
            select(Explanation)
            .where(Explanation.plan_id == plan_id)
            .order_by(Explanation.created_at.desc())
        )
        return result.scalars().all()
