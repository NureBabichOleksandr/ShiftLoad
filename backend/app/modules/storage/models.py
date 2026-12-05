import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, uuid_pk


class Storage(Base):
    __tablename__ = "storages"
    __table_args__ = (
        CheckConstraint("capacity_wh > 0", name="capacity_positive"),
        CheckConstraint("reserve_pct BETWEEN 0 AND 100", name="reserve_range"),
        CheckConstraint("max_power_w > 0", name="max_power_positive"),
    )

    storage_id: Mapped[uuid.UUID] = uuid_pk()
    site_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sites.site_id", ondelete="CASCADE"), index=True, nullable=False
    )
    capacity_wh: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    reserve_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    max_power_w: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
