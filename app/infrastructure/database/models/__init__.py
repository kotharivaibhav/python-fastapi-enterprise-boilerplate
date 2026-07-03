"""ORM models — import all models here so Alembic detects them."""

from app.infrastructure.database.models.document import DocumentBlockModel, DocumentModel
from app.infrastructure.database.models.board import BoardListModel, BoardModel
from app.infrastructure.database.models.card import CardAssigneeModel, CardModel
from app.infrastructure.database.models.channel import ChannelMemberModel, ChannelModel
from app.infrastructure.database.models.message import MessageModel
from app.infrastructure.database.models.user import UserModel
from app.infrastructure.database.models.workspace import WorkspaceModel
from app.infrastructure.database.models.workspace_member import WorkspaceMemberModel

__all__ = [
    "BoardListModel",
    "BoardModel",
    "CardAssigneeModel",
    "CardModel",
    "ChannelMemberModel",
    "ChannelModel",
    "DocumentBlockModel",
    "DocumentModel",
    "MessageModel",
    "UserModel",
    "WorkspaceMemberModel",
    "WorkspaceModel",
]
