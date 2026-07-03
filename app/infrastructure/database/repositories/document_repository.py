"""Document repository — pages and nested blocks."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities.document import Document
from app.domain.entities.document_block import DocumentBlock
from app.domain.enums.block_type import BlockType
from app.infrastructure.database.models.document import DocumentBlockModel, DocumentModel

POSITION_GAP = 1024


class DocumentRepository:
    async def create_document(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        title: str,
        created_by: UUID,
    ) -> Document:
        model = DocumentModel(
            workspace_id=workspace_id,
            title=title,
            created_by=created_by,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_document(model)

    async def get_document(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        document_id: UUID,
    ) -> Document | None:
        result = await session.execute(
            select(DocumentModel).where(
                DocumentModel.id == document_id,
                DocumentModel.workspace_id == workspace_id,
                DocumentModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_document(model) if model else None

    async def list_documents(self, session: AsyncSession, workspace_id: UUID) -> list[Document]:
        result = await session.execute(
            select(DocumentModel)
            .where(DocumentModel.workspace_id == workspace_id, DocumentModel.is_active.is_(True))
            .order_by(DocumentModel.updated_at.desc())
        )
        return [self._to_document(model) for model in result.scalars().all()]

    async def update_document(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        expected_version: int,
        title: str,
    ) -> Document | None:
        result = await session.execute(
            update(DocumentModel)
            .where(
                DocumentModel.id == document_id,
                DocumentModel.workspace_id == workspace_id,
                DocumentModel.version == expected_version,
                DocumentModel.is_active.is_(True),
            )
            .values(title=title, version=expected_version + 1)
        )
        if result.rowcount == 0:
            return None
        return await self.get_document(session, workspace_id, document_id)

    async def deactivate_document(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        document_id: UUID,
    ) -> bool:
        result = await session.execute(
            update(DocumentModel)
            .where(
                DocumentModel.id == document_id,
                DocumentModel.workspace_id == workspace_id,
                DocumentModel.is_active.is_(True),
            )
            .values(is_active=False)
        )
        return result.rowcount > 0

    async def create_block(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        document_id: UUID,
        parent_id: UUID | None,
        block_type: BlockType,
        content: dict[str, Any],
        created_by: UUID,
    ) -> DocumentBlock:
        position = await self._next_block_position(session, document_id, parent_id)
        model = DocumentBlockModel(
            document_id=document_id,
            workspace_id=workspace_id,
            parent_id=parent_id,
            block_type=block_type.value,
            content=content,
            position=position,
            created_by=created_by,
        )
        session.add(model)
        await session.flush()
        await session.refresh(model)
        return self._to_block(model)

    async def get_block(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        document_id: UUID,
        block_id: UUID,
    ) -> DocumentBlock | None:
        result = await session.execute(
            select(DocumentBlockModel).where(
                DocumentBlockModel.id == block_id,
                DocumentBlockModel.document_id == document_id,
                DocumentBlockModel.workspace_id == workspace_id,
                DocumentBlockModel.is_active.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_block(model) if model else None

    async def list_blocks(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        document_id: UUID,
        *,
        parent_id: UUID | None = None,
    ) -> list[DocumentBlock]:
        query = select(DocumentBlockModel).where(
            DocumentBlockModel.document_id == document_id,
            DocumentBlockModel.workspace_id == workspace_id,
            DocumentBlockModel.is_active.is_(True),
        )
        if parent_id is None:
            query = query.where(DocumentBlockModel.parent_id.is_(None))
        else:
            query = query.where(DocumentBlockModel.parent_id == parent_id)
        result = await session.execute(query.order_by(DocumentBlockModel.position.asc()))
        return [self._to_block(model) for model in result.scalars().all()]

    async def list_all_blocks(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        document_id: UUID,
    ) -> list[DocumentBlock]:
        result = await session.execute(
            select(DocumentBlockModel)
            .where(
                DocumentBlockModel.document_id == document_id,
                DocumentBlockModel.workspace_id == workspace_id,
                DocumentBlockModel.is_active.is_(True),
            )
            .order_by(DocumentBlockModel.position.asc())
        )
        return [self._to_block(model) for model in result.scalars().all()]

    async def update_block(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        block_id: UUID,
        expected_version: int,
        block_type: BlockType | None = None,
        content: dict[str, Any] | None = None,
        position: int | None = None,
        parent_id: UUID | None = None,
        clear_parent: bool = False,
    ) -> DocumentBlock | None:
        values: dict[str, object] = {"version": expected_version + 1}
        if block_type is not None:
            values["block_type"] = block_type.value
        if content is not None:
            values["content"] = content
        if position is not None:
            values["position"] = position
        if clear_parent:
            values["parent_id"] = None
        elif parent_id is not None:
            values["parent_id"] = parent_id

        result = await session.execute(
            update(DocumentBlockModel)
            .where(
                DocumentBlockModel.id == block_id,
                DocumentBlockModel.workspace_id == workspace_id,
                DocumentBlockModel.version == expected_version,
                DocumentBlockModel.is_active.is_(True),
            )
            .values(**values)
        )
        if result.rowcount == 0:
            return None

        block_result = await session.execute(
            select(DocumentBlockModel).where(DocumentBlockModel.id == block_id)
        )
        model = block_result.scalar_one_or_none()
        return self._to_block(model) if model else None

    async def deactivate_block(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        block_id: UUID,
    ) -> bool:
        result = await session.execute(
            update(DocumentBlockModel)
            .where(
                DocumentBlockModel.id == block_id,
                DocumentBlockModel.workspace_id == workspace_id,
                DocumentBlockModel.is_active.is_(True),
            )
            .values(is_active=False)
        )
        return result.rowcount > 0

    async def _next_block_position(
        self,
        session: AsyncSession,
        document_id: UUID,
        parent_id: UUID | None,
    ) -> int:
        query = select(func.coalesce(func.max(DocumentBlockModel.position), 0)).where(
            DocumentBlockModel.document_id == document_id,
            DocumentBlockModel.is_active.is_(True),
        )
        if parent_id is None:
            query = query.where(DocumentBlockModel.parent_id.is_(None))
        else:
            query = query.where(DocumentBlockModel.parent_id == parent_id)
        result = await session.execute(query)
        return int(result.scalar_one()) + POSITION_GAP

    @staticmethod
    def _to_document(model: DocumentModel) -> Document:
        return Document(
            id=model.id,
            workspace_id=model.workspace_id,
            title=model.title,
            created_by=model.created_by,
            version=model.version,
            is_active=model.is_active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    @staticmethod
    def _to_block(model: DocumentBlockModel) -> DocumentBlock:
        return DocumentBlock(
            id=model.id,
            document_id=model.document_id,
            workspace_id=model.workspace_id,
            parent_id=model.parent_id,
            block_type=BlockType(model.block_type),
            content=dict(model.content),
            position=model.position,
            created_by=model.created_by,
            version=model.version,
            is_active=model.is_active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
