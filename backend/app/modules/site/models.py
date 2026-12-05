import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, CreatedAtMixin, str_enum, uuid_pk
from app.modules.site.enums import MemberRole, Strategy


class Site(Base, CreatedAtMixin):
    __tablename__ = "sites"
    __table_args__ = (CheckConstraint("pv_peak_power_w > 0", name="pv_peak_power_positive"),)

    site_id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), server_default="Europe/Kyiv", nullable=False)
    strategy: Mapped[Strategy] = mapped_column(str_enum(Strategy, "strategy", 20), nullable=False)
    pv_peak_power_w: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    auto_accept_plans: Mapped[bool] = mapped_column(server_default=false(), nullable=False)


class UserSite(Base):
    __tablename__ = "user_site"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True
    )
    site_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sites.site_id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[MemberRole] = mapped_column(str_enum(MemberRole, "role", 20), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
