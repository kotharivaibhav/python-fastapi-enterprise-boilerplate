"""Workspace membership ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.enums.role import Role
from app.infrastructure.database.base import Base, UUIDPrimaryKeyMixin


class WorkspaceMemberModel(Base, UUIDPrimaryKeyMixin):
    """Many-to-many join between users and workspaces with per-workspace role."""

    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),)

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[Role] = mapped_column(
        SAEnum(Role, name="workspace_member_role", native_enum=False, length=20),
        default=Role.MEMBER,
        server_default=Role.MEMBER.value,
        nullable=False,
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    workspace: Mapped[WorkspaceModel] = relationship(back_populates="members")

    def __repr__(self) -> str:
        return f"<WorkspaceMemberModel workspace={self.workspace_id} user={self.user_id}>"
