import logging
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise

from app.core.schemas import PageParams
from app.modules.device.repository import DeviceRepository
from app.modules.forecasting.models import Forecast
from app.modules.forecasting.service import ForecastingService
from app.modules.node.models import Node
from app.modules.notification.enums import NotificationType
from app.modules.notification.service import NotificationService
from app.modules.planning.enums import PlanStatus, PlanStrategy
from app.modules.planning.exceptions import (
    BaselineNotAcceptableError,
    InvalidSlotsError,
    PlanExistsError,
    PlanNotFoundError,
    PlanNotProposedError,
)
from app.modules.planning.models import Plan
from app.modules.planning.repository import PlanRepository
from app.modules.planning.schemas import (
    DeviceSchedule,
    NodeSchedule,
    PlanCreate,
    PlanSlotIn,
    ScheduleSlot,
)
from app.modules.site.models import Site
from app.modules.site.service import SiteService

logger = logging.getLogger("shiftload.planning")

HORIZON = timedelta(hours=24)


class PlanningService:
    """Load plans: creation, acceptance, rejection (MF-6, MF-7, MF-11).

    Invariant: a site has at most one accepted plan (db-schema.md, section 10.2);
    accepting a new plan moves the previous one to 'expired' in the same transaction.
    """

    def __init__(
        self,
        plan_repo: PlanRepository,
        device_repo: DeviceRepository,
        forecasting_service: ForecastingService,
        site_service: SiteService,
        notification_service: NotificationService,
    ) -> None:
        self.plan_repo = plan_repo
        self.device_repo = device_repo
        self.forecasting_service = forecasting_service
        self.site_service = site_service
        self.notification_service = notification_service

    async def create(self, user_id: uuid.UUID, data: PlanCreate) -> Plan:
        forecast = await self.forecasting_service.get(user_id, data.forecast_id)
        site = await self.site_service.require_access(user_id, forecast.site_id, owner=True)
        if await self.plan_repo.get_by_strategy(forecast.forecast_id, data.strategy):
            raise PlanExistsError()
        await self._validate_slots(forecast, data.slots)

        plan = await self.plan_repo.create_with_slots(
            **data.model_dump(exclude={"slots"}),
            slots=[slot.model_dump() for slot in data.slots],
        )
        if site.auto_accept_plans and plan.strategy != PlanStrategy.BASELINE:
            plan = await self._accept(plan, site)

        await self.notification_service.notify(
            await self.site_service.member_ids(site.site_id),
            NotificationType.PLAN_READY,
            f"Plan '{plan.strategy}' for site '{site.name}' is {plan.status}.",
        )
        logger.info("plan created", extra={"plan_id": str(plan.plan_id)})
        return plan

    async def get(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> Plan:
        plan, _ = await self.get_with_site(user_id, plan_id)
        return plan

    async def get_with_site(
        self, user_id: uuid.UUID, plan_id: uuid.UUID, *, owner: bool = False
    ) -> tuple[Plan, Site]:
        """A plan together with its site and the access check (plan -> forecast -> site)."""
        plan = await self.plan_repo.get_with_slots(plan_id)
        if plan is None:
            raise PlanNotFoundError()
        forecast = await self.forecasting_service.get(user_id, plan.forecast_id)
        site = await self.site_service.require_access(user_id, forecast.site_id, owner=owner)
        return plan, site

    async def list_for_forecast(
        self, user_id: uuid.UUID, forecast_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Plan], int]:
        await self.forecasting_service.get(user_id, forecast_id)
        return await self.plan_repo.list_for_forecast(
            forecast_id, offset=params.offset, limit=params.limit
        )

    async def node_schedule(self, node: Node) -> NodeSchedule:
        """Schedules of the devices attached to the node (the node polls this, AD-6)."""
        devices = await self.device_repo.list_for_node(node.node_id)
        plan, slots = await self.plan_repo.get_accepted_slots_for_node(node.node_id)
        by_device: dict[uuid.UUID, list[ScheduleSlot]] = defaultdict(list)
        for slot in slots:
            by_device[slot.device_id].append(ScheduleSlot.model_validate(slot))
        return NodeSchedule(
            node_id=node.node_id,
            plan_id=plan.plan_id if plan else None,
            accepted_at=plan.accepted_at if plan else None,
            devices=[
                DeviceSchedule(
                    device_id=d.device_id,
                    channel_no=d.channel_no,
                    safe_state=d.safe_state,
                    slots=by_device[d.device_id],
                )
                for d in devices
                if d.channel_no is not None
            ],
        )

    async def accept(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> Plan:
        plan, site = await self.get_with_site(user_id, plan_id, owner=True)
        if plan.strategy == PlanStrategy.BASELINE:
            raise BaselineNotAcceptableError()
        plan = await self._lock_proposed(site, plan.plan_id)
        return await self._accept(plan, site)

    async def reject(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> Plan:
        plan, site = await self.get_with_site(user_id, plan_id, owner=True)
        plan = await self._lock_proposed(site, plan.plan_id)
        await self.plan_repo.update(plan, status=PlanStatus.REJECTED)
        return await self._reload(plan.plan_id)

    async def delete(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> None:
        plan, _ = await self.get_with_site(user_id, plan_id, owner=True)
        await self.plan_repo.delete(plan)

    async def _lock_proposed(self, site: Site, plan_id: uuid.UUID) -> Plan:
        """Locks the site and rereads the plan: the status is checked under the lock."""
        await self.site_service.lock_site(site.site_id)
        plan = await self._reload(plan_id)
        if plan.status != PlanStatus.PROPOSED:
            raise PlanNotProposedError()
        return plan

    async def _accept(self, plan: Plan, site: Site) -> Plan:
        """Called under the site lock (lock_site)."""
        await self.site_service.lock_site(site.site_id)
        forecast_ids = await self.forecasting_service.site_forecast_ids(site.site_id)
        previous = await self.plan_repo.list_accepted(forecast_ids)
        await self.plan_repo.set_status(
            [p.plan_id for p in previous if p.plan_id != plan.plan_id], PlanStatus.EXPIRED
        )
        # status and accepted_at in one UPDATE: CHECK ck_plans_accepted
        await self.plan_repo.update(plan, status=PlanStatus.ACCEPTED, accepted_at=datetime.now(UTC))
        return await self._reload(plan.plan_id)

    async def _reload(self, plan_id: uuid.UUID) -> Plan:
        plan = await self.plan_repo.get_with_slots(plan_id)
        if plan is None:
            raise PlanNotFoundError()
        return plan

    async def _validate_slots(self, forecast: Forecast, slots: Sequence[PlanSlotIn]) -> None:
        horizon_end = forecast.horizon_start + HORIZON
        devices = await self.device_repo.get_many([s.device_id for s in slots])
        by_device: dict[uuid.UUID, list[PlanSlotIn]] = defaultdict(list)
        for slot in slots:
            device = devices.get(slot.device_id)
            if device is None or device.site_id != forecast.site_id:
                raise InvalidSlotsError(
                    f"Device {slot.device_id} does not belong to the forecast's site"
                )
            if slot.start_at < forecast.horizon_start or slot.end_at > horizon_end:
                raise InvalidSlotsError("Slots must lie within the 24 h forecast horizon")
            by_device[slot.device_id].append(slot)
        for device_id, device_slots in by_device.items():
            device_slots.sort(key=lambda s: s.start_at)
            for prev, nxt in pairwise(device_slots):
                if nxt.start_at < prev.end_at:
                    raise InvalidSlotsError(f"Slots of device {device_id} overlap")
