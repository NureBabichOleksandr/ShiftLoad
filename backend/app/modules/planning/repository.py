import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.repositories import BaseRepository
from app.modules.device.models import Device
from app.modules.planning.enums import PlanStatus, PlanStrategy
from app.modules.planning.models import Plan, PlanSlot


class PlanRepository(BaseRepository[Plan]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Plan, session)

    async def get_with_slots(self, plan_id: uuid.UUID) -> Plan | None:
        return await self.session.scalar(
            select(Plan)
            .options(selectinload(Plan.slots))
            .where(Plan.plan_id == plan_id)
            .execution_options(populate_existing=True)
        )

    async def get_by_strategy(self, forecast_id: uuid.UUID, strategy: PlanStrategy) -> Plan | None:
        return await self.session.scalar(
            select(Plan).where(Plan.forecast_id == forecast_id, Plan.strategy == strategy)
        )

    async def create_with_slots(self, *, slots: Sequence[dict[str, Any]], **fields: Any) -> Plan:
        plan = Plan(**fields, slots=[PlanSlot(**slot) for slot in slots])
        self.session.add(plan)
        await self.session.flush()
        created = await self.get_with_slots(plan.plan_id)
        assert created is not None
        return created

    async def list_for_forecast(
        self, forecast_id: uuid.UUID, *, offset: int, limit: int
    ) -> tuple[Sequence[Plan], int]:
        stmt = select(Plan).where(Plan.forecast_id == forecast_id).order_by(Plan.created_at)
        return await self.paginate(stmt, offset=offset, limit=limit)

    async def list_accepted(self, forecast_ids: Sequence[uuid.UUID]) -> Sequence[Plan]:
        if not forecast_ids:
            return []
        result = await self.session.execute(
            select(Plan).where(
                Plan.forecast_id.in_(forecast_ids), Plan.status == PlanStatus.ACCEPTED
            )
        )
        return result.scalars().all()

    async def get_accepted_slots_for_node(
        self, node_id: uuid.UUID
    ) -> tuple[Plan | None, Sequence[PlanSlot]]:
        """The accepted plan that covers the node's devices, and the slots of those devices."""
        result = await self.session.execute(
            select(Plan, PlanSlot)
            .join(PlanSlot, PlanSlot.plan_id == Plan.plan_id)
            .join(Device, Device.device_id == PlanSlot.device_id)
            .where(Device.node_id == node_id, Plan.status == PlanStatus.ACCEPTED)
            .order_by(PlanSlot.start_at)
        )
        rows = result.all()
        return (rows[0][0] if rows else None), [slot for _, slot in rows]

    async def set_status(self, plan_ids: Sequence[uuid.UUID], status: PlanStatus) -> None:
        if plan_ids:
            await self.session.execute(
                update(Plan).where(Plan.plan_id.in_(plan_ids)).values(status=status)
            )
