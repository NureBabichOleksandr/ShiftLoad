import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, str_enum, uuid_pk
from app.modules.node.enums import NodeStatus


class Node(Base):
    __tablename__ = "nodes"
    __table_args__ = (CheckConstraint("current_limit_ma > 0", name="current_limit_positive"),)

    node_id: Mapped[uuid.UUID] = uuid_pk()
    site_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sites.site_id", ondelete="SET NULL"), index=True, nullable=True
    )
    serial_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    firmware_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[NodeStatus] = mapped_column(
        str_enum(NodeStatus, "status", 20),
        server_default=NodeStatus.REGISTERED.value,
        nullable=False,
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_limit_ma: Mapped[int] = mapped_column(nullable=False)
