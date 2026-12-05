from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.explanation.repository import ExplanationRepository
from app.modules.explanation.service import ExplanationService
from app.modules.planning.dependencies import get_planning_service
from app.modules.planning.service import PlanningService


async def get_explanation_repository(session: SessionDep) -> ExplanationRepository:
    return ExplanationRepository(session)


async def get_explanation_service(
    explanation_repo: Annotated[ExplanationRepository, Depends(get_explanation_repository)],
    planning_service: Annotated[PlanningService, Depends(get_planning_service)],
) -> ExplanationService:
    return ExplanationService(explanation_repo, planning_service)
