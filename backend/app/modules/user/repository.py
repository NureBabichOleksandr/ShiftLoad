from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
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

    async def create_user(self, *, email: str, password_hash: str, name: str) -> User:
        return await self.create(
            email=await normalize_email(email), password_hash=password_hash, name=name
        )
