from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import Base, CreatedAtMixin, str_enum, uuid_pk
from app.modules.forecasting.enums import ForecastSource


class Forecast(Base, CreatedAtMixin):
    __tablename__ = "forecasts"
    __table_args__ = (Index("ix_forecasts_site_created", "site_id", text("created_at DESC")),)

    forecast_id: Mapped[uuid.UUID] = uuid_pk()
    site_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sites.site_id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[ForecastSource] = mapped_column(
        str_enum(ForecastSource, "source", 20), nullable=False
    )
    horizon_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    hours: Mapped[list[ForecastHour]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ForecastHour.hour_start",
        lazy="raise",
    )


class ForecastHour(Base):
    """One hour of a forecast (1NF: the repeating hourly_* group is moved to its own table)."""

    __tablename__ = "forecast_hours"
    __table_args__ = (
        CheckConstraint("demand_wh >= 0", name="demand_non_negative"),
        CheckConstraint("generation_wh >= 0", name="generation_non_negative"),
        UniqueConstraint("forecast_id", "hour_start", name="uq_forecast_hours_hour"),
    )

    forecast_hours_id: Mapped[uuid.UUID] = uuid_pk()
    forecast_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("forecasts.forecast_id", ondelete="CASCADE"), nullable=False
    )
    demand_wh: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    generation_wh: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    hour_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
