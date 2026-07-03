"""
User repository — translates between ORM models and domain entities.

Node.js equivalent: UserRepository class that wraps Prisma/TypeORM calls.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.user import User
from app.domain.enums.role import Role
from app.infrastructure.database.models.user import UserModel


class UserRepository:
    """SQLAlchemy implementation of UserRepositoryProtocol."""

    async def get_by_id(self, session: AsyncSession, user_id: UUID) -> User | None:
        result = await session.execute(select(UserModel).where(UserModel.id == user_id))
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_email(self, session: AsyncSession, email: str) -> User | None:
        result = await session.execute(
            select(UserModel).where(UserModel.email == email.lower())
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def create(
        self,
        session: AsyncSession,
        *,
        email: str,
        hashed_password: str,
        full_name: str,
    ) -> User:
        model = UserModel(
            email=email.lower(),
            hashed_password=hashed_password,
            full_name=full_name,
            role=Role.MEMBER,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_entity(model)

    async def email_exists(self, session: AsyncSession, email: str) -> bool:
        result = await session.execute(
            select(UserModel.id).where(UserModel.email == email.lower())
        )
        return result.scalar_one_or_none() is not None

    @staticmethod
    def _to_entity(model: UserModel) -> User:
        """Map ORM model → domain entity (anti-corruption layer)."""
        return User(
            id=model.id,
            email=model.email,
            full_name=model.full_name,
            is_active=model.is_active,
            is_verified=model.is_verified,
            role=model.role,
            created_at=model.created_at,
        )
