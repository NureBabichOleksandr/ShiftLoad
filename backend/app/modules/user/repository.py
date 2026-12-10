from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.user.enums import UserRole
from app.modules.user.models import User


async def normalize_email(email: str) -> str:
    return email.strip().lower()


class UserRepository(BaseRepository[User]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(
            select(User).where(User.email == await normalize_email(email))
        )

    async def create_user(
        self, *, email: str, password_hash: str, name: str, role: UserRole = UserRole.USER
    ) -> User:
        return await self.create(
            email=await normalize_email(email), password_hash=password_hash, name=name, role=role
        )

    async def search(
        self,
        *,
        role: UserRole | None,
        is_active: bool | None,
        query: str | None,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[User], int]:
        stmt = select(User)
        if role is not None:
            stmt = stmt.where(User.role == role)
        if is_active is not None:
            stmt = stmt.where(User.is_active.is_(is_active))
        if query:
            pattern = f"%{query.strip().lower()}%"
            stmt = stmt.where(User.email.like(pattern) | User.name.ilike(pattern))
        return await self.paginate(
            stmt.order_by(User.created_at.desc()), offset=offset, limit=limit
        )
