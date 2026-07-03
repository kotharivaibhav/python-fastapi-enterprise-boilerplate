"""Database layer integration tests."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.manager import DatabaseManager
from app.infrastructure.database.models.user import UserModel


@pytest.mark.asyncio
async def test_database_manager_health_check(db_manager: DatabaseManager) -> None:
    assert await db_manager.health_check() is True


@pytest.mark.asyncio
async def test_user_model_persist_and_query(db_session: AsyncSession) -> None:
    user = UserModel(
        id=uuid.uuid4(),
        email="alice@collabforge.io",
        hashed_password="hashed-placeholder",
        full_name="Alice Smith",
    )
    db_session.add(user)
    await db_session.commit()

    result = await db_session.execute(
        select(UserModel).where(UserModel.email == "alice@collabforge.io")
    )
    fetched = result.scalar_one()

    assert fetched.id == user.id
    assert fetched.full_name == "Alice Smith"
    assert fetched.is_active is True
    assert fetched.is_verified is False
