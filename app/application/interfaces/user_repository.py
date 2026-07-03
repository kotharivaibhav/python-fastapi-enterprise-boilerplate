"""
User repository interface (port).

Python concept: Protocol — structural typing (duck typing with type checks).
Node.js equivalent: TypeScript interface IUserRepository.
"""

from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.user import User


class UserRepositoryProtocol(Protocol):
    async def get_by_id(self, session: AsyncSession, user_id: UUID) -> User | None: ...

    async def get_by_email(self, session: AsyncSession, email: str) -> User | None: ...

    async def create(
        self,
        session: AsyncSession,
        *,
        email: str,
        hashed_password: str,
        full_name: str,
    ) -> User: ...

    async def email_exists(self, session: AsyncSession, email: str) -> bool: ...
