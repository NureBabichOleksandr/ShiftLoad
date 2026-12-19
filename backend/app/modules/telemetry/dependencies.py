from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.node.dependencies import get_node_service
from app.modules.node.service import NodeService
from app.modules.telemetry.repository import ChannelMeasurementRepository, MeasurementRepository
from app.modules.telemetry.service import TelemetryService


async def get_measurement_repository(session: SessionDep) -> MeasurementRepository:
    return MeasurementRepository(session)


async def get_channel_measurement_repository(session: SessionDep) -> ChannelMeasurementRepository:
    return ChannelMeasurementRepository(session)


async def get_telemetry_service(
    measurement_repo: Annotated[MeasurementRepository, Depends(get_measurement_repository)],
    channel_repo: Annotated[
        ChannelMeasurementRepository, Depends(get_channel_measurement_repository)
    ],
    node_service: Annotated[NodeService, Depends(get_node_service)],
) -> TelemetryService:
    return TelemetryService(measurement_repo, channel_repo, node_service)
