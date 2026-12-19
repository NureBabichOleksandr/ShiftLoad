import uuid
from datetime import datetime

from sqlalchemy import REAL, Boolean, CheckConstraint, DateTime, ForeignKey, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base


class Measurement(Base):
    """TimescaleDB hypertable; create_hypertable is executed in the migration."""

    __tablename__ = "measurements"
    __table_args__ = (
        CheckConstraint("voltage_v >= 0", name="voltage_non_negative"),
        CheckConstraint("current_a >= 0", name="current_non_negative"),
        CheckConstraint("illuminance_lux >= 0", name="illuminance_non_negative"),
        CheckConstraint("storage_soc_pct BETWEEN 0 AND 100", name="soc_range"),
    )

    node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("nodes.node_id", ondelete="CASCADE"), primary_key=True
    )
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    voltage_v: Mapped[float] = mapped_column(REAL(), nullable=False)
    current_a: Mapped[float] = mapped_column(REAL(), nullable=False)
    illuminance_lux: Mapped[float | None] = mapped_column(REAL(), nullable=True)
    storage_soc_pct: Mapped[float | None] = mapped_column(REAL(), nullable=True)


class ChannelMeasurement(Base):
    """Per-channel meter reading of a node (one load per channel); TimescaleDB hypertable."""

    __tablename__ = "channel_measurements"
    __table_args__ = (
        CheckConstraint("channel_no >= 0", name="channel_non_negative"),
        CheckConstraint("voltage_v >= 0", name="voltage_non_negative"),
        CheckConstraint("current_a >= 0", name="current_non_negative"),
    )

    node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("nodes.node_id", ondelete="CASCADE"), primary_key=True
    )
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    channel_no: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    voltage_v: Mapped[float] = mapped_column(REAL(), nullable=False)
    current_a: Mapped[float] = mapped_column(REAL(), nullable=False)
    is_on: Mapped[bool] = mapped_column(Boolean, nullable=False)
