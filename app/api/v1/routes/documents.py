"""Document routes — Notion-style pages nested under workspaces."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUserDep, DbSessionDep, DocumentServiceDep
from app.api.v1.schemas.document import (
    BlockResponse,
    CreateBlockRequest,
    CreateDocumentRequest,
    DocumentDetailResponse,
    DocumentResponse,
    UpdateBlockRequest,
    UpdateDocumentRequest,
)
from app.domain.entities.document import Document
from app.domain.entities.document_block import DocumentBlock

router = APIRouter(prefix="/workspaces/{workspace_id}/documents", tags=["Documents"])


def _to_document(document: Document) -> DocumentResponse:
    return DocumentResponse(
        id=document.id,
        workspace_id=document.workspace_id,
        title=document.title,
        created_by=document.created_by,
        version=document.version,
        is_active=document.is_active,
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def _to_block(block: DocumentBlock) -> BlockResponse:
    return BlockResponse(
        id=block.id,
        document_id=block.document_id,
        workspace_id=block.workspace_id,
        parent_id=block.parent_id,
        block_type=block.block_type,
        content=block.content,
        position=block.position,
        created_by=block.created_by,
        version=block.version,
        is_active=block.is_active,
        created_at=block.created_at,
        updated_at=block.updated_at,
    )


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    workspace_id: UUID,
    body: CreateDocumentRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> DocumentResponse:
    document = await document_service.create_document(
        db,
        workspace_id=workspace_id,
        actor=current_user,
        title=body.title,
    )
    return _to_document(document)


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    workspace_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> list[DocumentResponse]:
    documents = await document_service.list_documents(
        db, workspace_id=workspace_id, actor=current_user
    )
    return [_to_document(document) for document in documents]


@router.get("/{document_id}", response_model=DocumentDetailResponse)
async def get_document(
    workspace_id: UUID,
    document_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> DocumentDetailResponse:
    document, blocks = await document_service.get_document_with_blocks(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        actor=current_user,
    )
    return DocumentDetailResponse(
        document=_to_document(document),
        blocks=[_to_block(block) for block in blocks],
    )


@router.patch("/{document_id}", response_model=DocumentResponse)
async def update_document(
    workspace_id: UUID,
    document_id: UUID,
    body: UpdateDocumentRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> DocumentResponse:
    document = await document_service.update_document(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        actor=current_user,
        expected_version=body.version,
        title=body.title,
    )
    return _to_document(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    workspace_id: UUID,
    document_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> None:
    await document_service.delete_document(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        actor=current_user,
    )


@router.post(
    "/{document_id}/blocks",
    response_model=BlockResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_block(
    workspace_id: UUID,
    document_id: UUID,
    body: CreateBlockRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> BlockResponse:
    block = await document_service.create_block(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        actor=current_user,
        block_type=body.block_type,
        content=body.content,
        parent_id=body.parent_id,
    )
    return _to_block(block)


@router.get("/{document_id}/blocks", response_model=list[BlockResponse])
async def list_blocks(
    workspace_id: UUID,
    document_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
    parent_id: UUID | None = Query(default=None),
) -> list[BlockResponse]:
    blocks = await document_service.list_blocks(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        actor=current_user,
        parent_id=parent_id,
    )
    return [_to_block(block) for block in blocks]


@router.patch("/{document_id}/blocks/{block_id}", response_model=BlockResponse)
async def update_block(
    workspace_id: UUID,
    document_id: UUID,
    block_id: UUID,
    body: UpdateBlockRequest,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> BlockResponse:
    block = await document_service.update_block(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        block_id=block_id,
        actor=current_user,
        expected_version=body.version,
        block_type=body.block_type,
        content=body.content,
        position=body.position,
        parent_id=body.parent_id,
    )
    return _to_block(block)


@router.delete("/{document_id}/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_block(
    workspace_id: UUID,
    document_id: UUID,
    block_id: UUID,
    db: DbSessionDep,
    current_user: CurrentUserDep,
    document_service: DocumentServiceDep,
) -> None:
    await document_service.delete_block(
        db,
        workspace_id=workspace_id,
        document_id=document_id,
        block_id=block_id,
        actor=current_user,
    )
