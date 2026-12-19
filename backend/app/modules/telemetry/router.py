import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime

from app.core.pagination import PageDep
from app.core.schemas import Page, build_page
from app.modules.node.dependencies import CurrentNode
from app.modules.telemetry.dependencies import get_telemetry_service
from app.modules.telemetry.schemas import (
    BatchResult,
    ChannelMeasurementRead,
    MeasurementBatch,
    MeasurementRead,
)
from app.modules.telemetry.service import TelemetryService
from app.modules.user.dependencies import CurrentUser

router = APIRouter(prefix="/telemetry", tags=["telemetry"])

Service = Annotated[TelemetryService, Depends(get_telemetry_service)]


@router.post(
    "",
    response_model=BatchResult,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a measurement batch (node, X-Device-Key); idempotent",
)
async def upload_measurements(
    batch: MeasurementBatch, node: CurrentNode, service: Service
) -> BatchResult:
    received, inserted = await service.ingest(node, batch)
    return BatchResult(received=received, inserted=inserted, duplicates=received - inserted)


@router.get(
    "/channels",
    response_model=Page[ChannelMeasurementRead],
    summary="Per-channel readings of a node over a period [from, to), newest first",
)
async def list_channel_measurements(
    node_id: Annotated[uuid.UUID, Query()],
    start: Annotated[AwareDatetime, Query(alias="from")],
    end: Annotated[AwareDatetime, Query(alias="to")],
    user: CurrentUser,
    service: Service,
    params: PageDep,
    channel_no: Annotated[int | None, Query(ge=0)] = None,
) -> Page[ChannelMeasurementRead]:
    items, total = await service.list_channels_for_node(
        user.user_id, node_id, start=start, end=end, channel_no=channel_no, params=params
    )
    return await build_page(ChannelMeasurementRead, items, total, params)


@router.get(
    "",
    response_model=Page[MeasurementRead],
    summary="Measurements of a node over a period [from, to), newest first",
)
async def list_measurements(
    node_id: Annotated[uuid.UUID, Query()],
    start: Annotated[AwareDatetime, Query(alias="from")],
    end: Annotated[AwareDatetime, Query(alias="to")],
    user: CurrentUser,
    service: Service,
    params: PageDep,
) -> Page[MeasurementRead]:
    items, total = await service.list_for_node(
        user.user_id, node_id, start=start, end=end, params=params
    )
    return await build_page(MeasurementRead, items, total, params)
