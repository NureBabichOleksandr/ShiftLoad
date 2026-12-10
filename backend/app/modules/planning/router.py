import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.node.dependencies import CurrentNode
from app.modules.planning.dependencies import get_planning_service
from app.modules.planning.schemas import (
    NodeSchedule,
    PlanComparison,
    PlanCreate,
    PlanDetail,
    PlanGenerate,
    PlanRead,
)
from app.modules.planning.service import PlanningService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/plans", tags=["planning"])
schedule_router = APIRouter(prefix="/nodes", tags=["schedule"])

Service = Annotated[PlanningService, Depends(get_planning_service)]


@router.post(
    "",
    response_model=PlanDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a plan for a forecast (owner); auto-accepted if the site allows it",
)
async def create_plan(data: PlanCreate, user: CurrentUser, service: Service) -> PlanDetail:
    return PlanDetail.model_validate(await service.create(user.user_id, data))


@router.post(
    "/generate",
    response_model=PlanDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Build a plan with the rule controller (owner); auto-accepted if the site allows it",
)
async def generate_plan(data: PlanGenerate, user: CurrentUser, service: Service) -> PlanDetail:
    return PlanDetail.model_validate(await service.generate(user.user_id, data))


@router.get(
    "/compare",
    response_model=PlanComparison,
    summary="Compare all strategies on a forecast against the baseline (nothing is stored)",
)
async def compare_plans(
    forecast_id: Annotated[uuid.UUID, Query()], user: CurrentUser, service: Service
) -> PlanComparison:
    return await service.compare(user.user_id, forecast_id)


@router.get("", response_model=Page[PlanRead], summary="List plans of a forecast")
async def list_plans(
    forecast_id: Annotated[uuid.UUID, Query()],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[PlanRead]:
    items, total = await service.list_for_forecast(user.user_id, forecast_id, params)
    return await build_page(PlanRead, items, total, params)


@router.get("/{plan_id}", response_model=PlanDetail, summary="Get a plan with its slots")
async def get_plan(plan_id: uuid.UUID, user: CurrentUser, service: Service) -> PlanDetail:
    return PlanDetail.model_validate(await service.get(user.user_id, plan_id))


@router.post(
    "/{plan_id}/accept",
    response_model=PlanDetail,
    summary="Accept a proposed plan (owner); the previously accepted plan expires",
)
async def accept_plan(plan_id: uuid.UUID, user: CurrentUser, service: Service) -> PlanDetail:
    return PlanDetail.model_validate(await service.accept(user.user_id, plan_id))


@router.post(
    "/{plan_id}/reject", response_model=PlanDetail, summary="Reject a proposed plan (owner)"
)
async def reject_plan(plan_id: uuid.UUID, user: CurrentUser, service: Service) -> PlanDetail:
    return PlanDetail.model_validate(await service.reject(user.user_id, plan_id))


@router.delete(
    "/{plan_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a plan (owner)"
)
async def delete_plan(plan_id: uuid.UUID, user: CurrentUser, service: Service) -> None:
    await service.delete(user.user_id, plan_id)


@schedule_router.get(
    "/self/schedule",
    response_model=NodeSchedule,
    summary="Schedules of the devices attached to the calling node (X-Device-Key)",
)
async def get_node_schedule(node: CurrentNode, service: Service) -> NodeSchedule:
    return await service.node_schedule(node)
