from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import Base, CreatedAtMixin, str_enum, uuid_pk
from app.modules.planning.enums import PlanStatus, PlanStrategy, SlotReason, SlotState


class Plan(Base, CreatedAtMixin):
    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint("status <> 'accepted' OR accepted_at IS NOT NULL", name="accepted"),
        CheckConstraint("self_consumption_wh >= 0", name="self_consumption_non_negative"),
        CheckConstraint("grid_import_wh >= 0", name="grid_import_non_negative"),
        UniqueConstraint("forecast_id", "strategy", name="uq_plans_forecast_strategy"),
    )

    plan_id: Mapped[uuid.UUID] = uuid_pk()
    forecast_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("forecasts.forecast_id", ondelete="CASCADE"), nullable=False
    )
    strategy: Mapped[PlanStrategy] = mapped_column(
        str_enum(PlanStrategy, "strategy", 20), nullable=False
    )
    status: Mapped[PlanStatus] = mapped_column(
        str_enum(PlanStatus, "status", 20),
        server_default=PlanStatus.PROPOSED.value,
        nullable=False,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # KPI snapshot: a plan is immutable while the tariff may change
    self_consumption_wh: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    grid_import_wh: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)

    slots: Mapped[list[PlanSlot]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PlanSlot.start_at",
        lazy="raise",
    )


class PlanSlot(Base):
    __tablename__ = "plan_slots"
    __table_args__ = (
        CheckConstraint("end_at > start_at", name="interval"),
        Index("ix_plan_slots_device_start", "device_id", "start_at"),
    )

    slot_id: Mapped[uuid.UUID] = uuid_pk()
    device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plans.plan_id", ondelete="CASCADE"), index=True, nullable=False
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[SlotState] = mapped_column(str_enum(SlotState, "state", 3), nullable=False)
    reason: Mapped[SlotReason] = mapped_column(str_enum(SlotReason, "reason", 20), nullable=False)
