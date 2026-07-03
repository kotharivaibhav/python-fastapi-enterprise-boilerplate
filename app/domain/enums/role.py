"""Domain role enum — RBAC foundation."""

from enum import Enum


class Role(str, Enum):
    """
    User roles for permission checks.

    Node.js equivalent: const Role = { ADMIN: 'admin', MEMBER: 'member' } as const;

    Hierarchy (future milestones):
        ADMIN > MEMBER > GUEST
    """

    ADMIN = "admin"
    MEMBER = "member"
    GUEST = "guest"
