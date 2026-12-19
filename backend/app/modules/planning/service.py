import logging
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

from app.core.schemas import PageParams
from app.modules.audit.enums import AuditAction
from app.modules.audit.service import AuditService
from app.modules.device.repository import DeviceRepository
from app.modules.forecasting.models import Forecast
from app.modules.forecasting.service import ForecastingService
from app.modules.node.models import Node
from app.modules.notification.enums import NotificationType
from app.modules.notification.service import NotificationService
from app.modules.planning.controller import (
    DeviceInput,
    HourInput,
    PlanDraft,
    ZoneInput,
    build_plan,
)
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
    PlanComparison,
    PlanCreate,
    PlanGenerate,
    PlanSlotIn,
    ScheduleSlot,
    StrategyResult,
)
from app.modules.site.models import Site
from app.modules.site.service import SiteService
from app.modules.tariff.repository import TariffRepository

logger = logging.getLogger("shiftload.planning")

HORIZON = timedelta(hours=24)


class PlanningService:
    """Load plans: creation, acceptance, rejection.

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
        audit_service: AuditService,
        tariff_repo: TariffRepository,
    ) -> None:
        self.tariff_repo = tariff_repo
        self.audit_service = audit_service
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

    async def generate(self, user_id: uuid.UUID, data: PlanGenerate) -> Plan:
        """The rule controller builds the plan, then it goes through the usual `create` path
        (validation, auto-accept, notification)."""
        forecast = await self.forecasting_service.get(user_id, data.forecast_id)
        site = await self.site_service.require_access(user_id, forecast.site_id, owner=True)
        strategy = data.strategy or PlanStrategy(site.strategy.value)
        draft = await self._draft(forecast, site, strategy)
        plan = await self.create(
            user_id,
            PlanCreate(
                forecast_id=forecast.forecast_id,
                strategy=strategy,
                self_consumption_wh=draft.self_consumption_wh,
                grid_import_wh=draft.grid_import_wh,
                cost=draft.cost,
                slots=[
                    PlanSlotIn(
                        device_id=s.device_id,
                        start_at=s.start_at,
                        end_at=s.end_at,
                        state=s.state,
                        reason=s.reason,
                    )
                    for s in draft.slots
                ],
            ),
        )
        await self._audit(AuditAction.PLAN_GENERATED, user_id, plan)
        return plan

    async def compare(self, user_id: uuid.UUID, forecast_id: uuid.UUID) -> PlanComparison:
        """All strategies on one forecast against the no-planning baseline; nothing is stored."""
        forecast = await self.forecasting_service.get(user_id, forecast_id)
        site = await self.site_service.require_access(user_id, forecast.site_id)
        drafts = {s: await self._draft(forecast, site, s) for s in PlanStrategy}
        base = drafts[PlanStrategy.BASELINE]
        return PlanComparison(
            forecast_id=forecast_id,
            results=[
                StrategyResult(
                    strategy=s,
                    self_consumption_wh=d.self_consumption_wh,
                    grid_import_wh=d.grid_import_wh,
                    cost=d.cost,
                    grid_import_saved_wh=base.grid_import_wh - d.grid_import_wh,
                    cost_saved=base.cost - d.cost,
                )
                for s, d in drafts.items()
            ],
        )

    async def _draft(self, forecast: Forecast, site: Site, strategy: PlanStrategy) -> PlanDraft:
        devices = await self.device_repo.list_all_for_site(site.site_id)
        zones = await self.tariff_repo.list_all_for_site(site.site_id)
        return await build_plan(
            strategy,
            [HourInput(h.hour_start, h.demand_wh, h.generation_wh) for h in forecast.hours],
            [
                DeviceInput(
                    d.device_id, d.declared_power_w, d.priority, d.window_start, d.window_end
                )
                for d in devices
            ],
            [ZoneInput(z.start_time, z.end_time, z.price_per_kwh) for z in zones],
            ZoneInfo(site.timezone),
        )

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
                    declared_power_w=d.declared_power_w,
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
        plan = await self._accept(plan, site)
        await self._audit(AuditAction.PLAN_ACCEPTED, user_id, plan)
        return plan

    async def reject(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> Plan:
        plan, site = await self.get_with_site(user_id, plan_id, owner=True)
        plan = await self._lock_proposed(site, plan.plan_id)
        await self.plan_repo.update(plan, status=PlanStatus.REJECTED)
        await self._audit(AuditAction.PLAN_REJECTED, user_id, plan)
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

    async def _audit(self, action: AuditAction, user_id: uuid.UUID, plan: Plan) -> None:
        await self.audit_service.record(
            action,
            actor_user_id=user_id,
            entity_type="plan",
            entity_id=plan.plan_id,
            details={"strategy": plan.strategy.value},
        )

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
