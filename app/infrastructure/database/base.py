"""
SQLAlchemy declarative base and shared model mixins.

Node.js equivalent: Prisma's base model patterns or TypeORM base entity.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import Uuid


class Base(DeclarativeBase):
    """
    Root class for all ORM models.

    Python concept: class inheritance — all models share metadata registry.
    SQLAlchemy uses this registry to create tables and run migrations.
    """

    pass


class UUIDPrimaryKeyMixin:
    """UUID primary key — better for distributed systems than auto-increment."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


class TimestampMixin:
    """
    Automatic created_at / updated_at columns.

    Node.js equivalent: Prisma's @updatedAt or TypeORM @UpdateDateColumn.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
