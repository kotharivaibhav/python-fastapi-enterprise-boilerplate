"""Document use cases — Notion-style pages and blocks."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.event_publisher import EventPublisherProtocol
from app.domain.entities.document import Document
from app.domain.entities.document_block import DocumentBlock
from app.domain.entities.user import User
from app.domain.enums.block_type import BlockType
from app.domain.events.realtime import RealtimeEventBuilder
from app.domain.exceptions import (
    DocumentBlockNotFoundError,
    DocumentNotFoundError,
    OptimisticLockError,
    WorkspaceAccessDeniedError,
    WorkspaceNotFoundError,
)
from app.infrastructure.database.repositories.document_repository import DocumentRepository
from app.infrastructure.database.repositories.workspace_repository import WorkspaceRepository
from app.infrastructure.realtime.noop import NoOpEventPublisher


class DocumentService:
    """Workspace-scoped document and block management."""

    def __init__(
        self,
        document_repository: DocumentRepository | None = None,
        workspace_repository: WorkspaceRepository | None = None,
        event_publisher: EventPublisherProtocol | None = None,
    ) -> None:
        self._documents = document_repository or DocumentRepository()
        self._workspaces = workspace_repository or WorkspaceRepository()
        self._events = event_publisher or NoOpEventPublisher()

    async def create_document(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
        title: str,
    ) -> Document:
        await self._require_workspace_member(session, workspace_id, actor.id)
        return await self._documents.create_document(
            session,
            workspace_id=workspace_id,
            title=title.strip(),
            created_by=actor.id,
        )

    async def list_documents(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        actor: User,
    ) -> list[Document]:
        await self._require_workspace_member(session, workspace_id, actor.id)
        return await self._documents.list_documents(session, workspace_id)

    async def get_document(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        actor: User,
    ) -> Document:
        document = await self._require_document(session, workspace_id, document_id, actor.id)
        return document

    async def get_document_with_blocks(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        actor: User,
    ) -> tuple[Document, list[DocumentBlock]]:
        document = await self._require_document(session, workspace_id, document_id, actor.id)
        blocks = await self._documents.list_all_blocks(session, workspace_id, document_id)
        return document, blocks

    async def update_document(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        actor: User,
        expected_version: int,
        title: str,
    ) -> Document:
        await self._require_document(session, workspace_id, document_id, actor.id)
        updated = await self._documents.update_document(
            session,
            workspace_id=workspace_id,
            document_id=document_id,
            expected_version=expected_version,
            title=title.strip(),
        )
        if updated is None:
            raise OptimisticLockError("Document was modified by another user. Refresh and try again.")
        await self._events.publish(
            RealtimeEventBuilder.document_updated(
                updated,
                change_type="title_updated",
                updated_by=actor.id,
            )
        )
        return updated

    async def delete_document(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        actor: User,
    ) -> None:
        await self._require_document(session, workspace_id, document_id, actor.id)
        if not await self._documents.deactivate_document(session, workspace_id, document_id):
            raise DocumentNotFoundError("Document not found")

    async def create_block(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        actor: User,
        block_type: BlockType,
        content: dict[str, Any],
        parent_id: UUID | None = None,
    ) -> DocumentBlock:
        document = await self._require_document(session, workspace_id, document_id, actor.id)
        if parent_id is not None:
            parent = await self._documents.get_block(
                session, workspace_id, document_id, parent_id
            )
            if parent is None:
                raise DocumentBlockNotFoundError("Parent block not found")

        block = await self._documents.create_block(
            session,
            workspace_id=workspace_id,
            document_id=document_id,
            parent_id=parent_id,
            block_type=block_type,
            content=content,
            created_by=actor.id,
        )
        await self._events.publish(
            RealtimeEventBuilder.document_updated(
                document,
                change_type="block_created",
                updated_by=actor.id,
                block=block,
            )
        )
        return block

    async def list_blocks(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        actor: User,
        parent_id: UUID | None = None,
    ) -> list[DocumentBlock]:
        await self._require_document(session, workspace_id, document_id, actor.id)
        return await self._documents.list_blocks(
            session, workspace_id, document_id, parent_id=parent_id
        )

    async def update_block(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        block_id: UUID,
        actor: User,
        expected_version: int,
        block_type: BlockType | None = None,
        content: dict[str, Any] | None = None,
        position: int | None = None,
        parent_id: UUID | None = None,
    ) -> DocumentBlock:
        document = await self._require_document(session, workspace_id, document_id, actor.id)
        existing = await self._documents.get_block(
            session, workspace_id, document_id, block_id
        )
        if existing is None:
            raise DocumentBlockNotFoundError("Block not found")

        if parent_id is not None:
            parent = await self._documents.get_block(
                session, workspace_id, document_id, parent_id
            )
            if parent is None:
                raise DocumentBlockNotFoundError("Parent block not found")

        updated = await self._documents.update_block(
            session,
            workspace_id=workspace_id,
            block_id=block_id,
            expected_version=expected_version,
            block_type=block_type,
            content=content,
            position=position,
            parent_id=parent_id,
        )
        if updated is None:
            raise OptimisticLockError("Block was modified by another user. Refresh and try again.")

        await self._events.publish(
            RealtimeEventBuilder.document_updated(
                document,
                change_type="block_updated",
                updated_by=actor.id,
                block=updated,
            )
        )
        return updated

    async def delete_block(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        block_id: UUID,
        actor: User,
    ) -> None:
        document = await self._require_document(session, workspace_id, document_id, actor.id)
        existing = await self._documents.get_block(
            session, workspace_id, document_id, block_id
        )
        if existing is None:
            raise DocumentBlockNotFoundError("Block not found")
        if not await self._documents.deactivate_block(session, workspace_id, block_id):
            raise DocumentBlockNotFoundError("Block not found")
        await self._events.publish(
            RealtimeEventBuilder.document_updated(
                document,
                change_type="block_deleted",
                updated_by=actor.id,
                block=existing,
            )
        )

    async def _require_document(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        document_id: UUID,
        user_id: UUID,
    ) -> Document:
        await self._require_workspace_member(session, workspace_id, user_id)
        document = await self._documents.get_document(session, workspace_id, document_id)
        if document is None:
            raise DocumentNotFoundError("Document not found")
        return document

    async def _require_workspace_member(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        user_id: UUID,
    ) -> None:
        workspace = await self._workspaces.get_by_id(session, workspace_id)
        if workspace is None:
            raise WorkspaceNotFoundError("Workspace not found")
        membership = await self._workspaces.get_membership(session, workspace_id, user_id)
        if membership is None:
            raise WorkspaceAccessDeniedError("You do not have access to this workspace")
