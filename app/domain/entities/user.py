"""
User domain entity — pure Python, no framework dependencies.

Node.js equivalent: a domain class/interface separate from your Prisma/TypeORM model.

Why separate from UserModel (ORM)?
- Domain rules don't leak into SQLAlchemy
- Testable without a database
- Swappable persistence (Postgres today, something else tomorrow)
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums.role import Role


@dataclass(frozen=True, slots=True)
class User:
    """
    Immutable user entity.

    Python concepts:
    - @dataclass: auto-generates __init__, __repr__, __eq__
    - frozen=True: immutable (like const object in TS)
    - slots=True: fixed attributes, lower memory (Python 3.10+)
    """

    id: UUID
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    role: Role
    created_at: datetime
