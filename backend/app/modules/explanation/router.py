import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.modules.explanation.dependencies import get_explanation_service
from app.modules.explanation.schemas import (
    ExplanationCreate,
    ExplanationGenerate,
    ExplanationRead,
)
from app.modules.explanation.service import ExplanationService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/explanations", tags=["explanations"])

Service = Annotated[ExplanationService, Depends(get_explanation_service)]


@router.post(
    "",
    response_model=ExplanationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Attach an explanation to a plan (owner)",
)
async def create_explanation(
    data: ExplanationCreate, user: CurrentUser, service: Service
) -> ExplanationRead:
    return ExplanationRead.model_validate(await service.create(user.user_id, data))


@router.post(
    "/generate",
    response_model=ExplanationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Explain a plan with the LLM, or a template if it is unavailable (owner)",
)
async def generate_explanation(
    data: ExplanationGenerate, user: CurrentUser, service: Service
) -> ExplanationRead:
    item = await service.generate(user.user_id, data.plan_id, data.language)
    return ExplanationRead.model_validate(item)


@router.get(
    "", response_model=list[ExplanationRead], summary="List explanations of a plan, newest first"
)
async def list_explanations(
    plan_id: Annotated[uuid.UUID, Query()], user: CurrentUser, service: Service
) -> list[ExplanationRead]:
    items = await service.list_for_plan(user.user_id, plan_id)
    return [ExplanationRead.model_validate(e) for e in items]


@router.get("/{explanation_id}", response_model=ExplanationRead, summary="Get an explanation")
async def get_explanation(
    explanation_id: uuid.UUID, user: CurrentUser, service: Service
) -> ExplanationRead:
    return ExplanationRead.model_validate(await service.get(user.user_id, explanation_id))


@router.delete(
    "/{explanation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an explanation (owner)",
)
async def delete_explanation(
    explanation_id: uuid.UUID, user: CurrentUser, service: Service
) -> None:
    await service.delete(user.user_id, explanation_id)
