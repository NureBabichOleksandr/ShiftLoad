import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, SmallInteger, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, str_enum, uuid_pk
from app.modules.node_event.enums import NodeEventKind


class NodeEvent(Base):
    """Event from the local log of a node (switching checks, limit trips, schedule changes).

    The node may resend events after a connection loss; the unique index keeps one copy.
    channel_no is -1 for node-wide events, so the unique index also covers them.
    """

    __tablename__ = "node_events"
    __table_args__ = (
        Index(
            "uq_node_events_identity",
            "node_id",
            "occurred_at",
            "kind",
            "channel_no",
            unique=True,
        ),
        Index("ix_node_events_node_time", "node_id", text("occurred_at DESC")),
    )

    event_id: Mapped[uuid.UUID] = uuid_pk()
    node_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("nodes.node_id", ondelete="CASCADE"), nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    kind: Mapped[NodeEventKind] = mapped_column(str_enum(NodeEventKind, "kind", 30), nullable=False)
    channel_no: Mapped[int] = mapped_column(SmallInteger, server_default="-1", nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
