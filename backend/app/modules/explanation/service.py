import uuid
from collections.abc import Sequence

from app.core.exceptions import NotFoundException
from app.modules.explanation.models import Explanation
from app.modules.explanation.repository import ExplanationRepository
from app.modules.explanation.schemas import ExplanationCreate
from app.modules.planning.service import PlanningService


class ExplanationService:
    """Plan explanations (MF-8). A leaf of the DAG: planning does not depend on it (AD-7)."""

    def __init__(
        self, explanation_repo: ExplanationRepository, planning_service: PlanningService
    ) -> None:
        self.explanation_repo = explanation_repo
        self.planning_service = planning_service

    async def create(self, user_id: uuid.UUID, data: ExplanationCreate) -> Explanation:
        await self.planning_service.get_with_site(user_id, data.plan_id, owner=True)
        return await self.explanation_repo.create(**data.model_dump())

    async def list_for_plan(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> Sequence[Explanation]:
        await self.planning_service.get_with_site(user_id, plan_id)
        return await self.explanation_repo.list_for_plan(plan_id)

    async def get(
        self, user_id: uuid.UUID, explanation_id: uuid.UUID, *, owner: bool = False
    ) -> Explanation:
        explanation = await self.explanation_repo.get_by_id(explanation_id)
        if explanation is None:
            raise NotFoundException("Explanation not found")
        await self.planning_service.get_with_site(user_id, explanation.plan_id, owner=owner)
        return explanation

    async def delete(self, user_id: uuid.UUID, explanation_id: uuid.UUID) -> None:
        explanation = await self.get(user_id, explanation_id, owner=True)
        await self.explanation_repo.delete(explanation)
