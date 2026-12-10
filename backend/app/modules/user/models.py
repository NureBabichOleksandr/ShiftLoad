import uuid

from sqlalchemy import Boolean, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, CreatedAtMixin, str_enum, uuid_pk
from app.modules.user.enums import UserRole


class User(Base, CreatedAtMixin):
    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # platform-wide role; site roles (owner, technician) live in user_site
    role: Mapped[UserRole] = mapped_column(
        str_enum(UserRole, "role", 5), server_default=UserRole.USER.value, nullable=False
    )
    # a blocked user (is_active = false) can neither log in nor use an issued token
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true(), nullable=False)
