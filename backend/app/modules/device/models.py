import uuid
from datetime import time
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Numeric,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, str_enum, uuid_pk
from app.modules.device.enums import SafeState


class Device(Base):
    __tablename__ = "devices"
    __table_args__ = (
        CheckConstraint("channel_no >= 0", name="channel_non_negative"),
        CheckConstraint("declared_power_w > 0", name="power_positive"),
        CheckConstraint("priority BETWEEN 1 AND 5", name="priority_range"),
        CheckConstraint("(node_id IS NULL) = (channel_no IS NULL)", name="channel"),
        CheckConstraint("(window_start IS NULL) = (window_end IS NULL)", name="window"),
        UniqueConstraint("node_id", "channel_no", name="uq_devices_node_channel"),
    )

    device_id: Mapped[uuid.UUID] = uuid_pk()
    site_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sites.site_id", ondelete="CASCADE"), index=True, nullable=False
    )
    node_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("nodes.node_id", ondelete="SET NULL"), nullable=True
    )
    channel_no: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    declared_power_w: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    window_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    window_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    safe_state: Mapped[SafeState] = mapped_column(
        str_enum(SafeState, "safe_state", 3),
        server_default=SafeState.OFF.value,
        nullable=False,
    )
