"""API exception handlers — map domain errors to HTTP responses."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.domain.exceptions import (
    BoardNotFoundError,
    BoardListNotFoundError,
    CannotRemoveOwnerError,
    CardNotFoundError,
    ChannelAccessDeniedError,
    ChannelAlreadyExistsError,
    ChannelNotFoundError,
    DomainError,
    DocumentBlockNotFoundError,
    DocumentNotFoundError,
    InactiveUserError,
    InsufficientPermissionError,
    InvalidCredentialsError,
    InvalidTokenError,
    MemberAlreadyExistsError,
    MemberNotFoundError,
    MessageNotFoundError,
    OptimisticLockError,
    TokenRevokedError,
    UserAlreadyExistsError,
    WorkspaceAccessDeniedError,
    WorkspaceNotFoundError,
)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach domain exception → HTTP status mappings."""

    @app.exception_handler(UserAlreadyExistsError)
    async def user_exists_handler(_request: Request, exc: UserAlreadyExistsError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": exc.message},
        )

    @app.exception_handler(MemberAlreadyExistsError)
    async def member_exists_handler(
        _request: Request, exc: MemberAlreadyExistsError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": exc.message},
        )

    @app.exception_handler(ChannelAlreadyExistsError)
    async def channel_exists_handler(
        _request: Request, exc: ChannelAlreadyExistsError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": exc.message},
        )

    @app.exception_handler(OptimisticLockError)
    async def optimistic_lock_handler(
        _request: Request, exc: OptimisticLockError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": exc.message},
        )

    @app.exception_handler(InvalidCredentialsError)
    async def invalid_credentials_handler(
        _request: Request, exc: InvalidCredentialsError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": exc.message},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.exception_handler(InactiveUserError)
    async def inactive_user_handler(_request: Request, exc: InactiveUserError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.message},
        )

    @app.exception_handler(InvalidTokenError)
    async def invalid_token_handler(_request: Request, exc: InvalidTokenError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": exc.message},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.exception_handler(TokenRevokedError)
    async def token_revoked_handler(_request: Request, exc: TokenRevokedError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": exc.message},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.exception_handler(WorkspaceNotFoundError)
    async def workspace_not_found_handler(
        _request: Request, exc: WorkspaceNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(MemberNotFoundError)
    async def member_not_found_handler(
        _request: Request, exc: MemberNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(ChannelNotFoundError)
    async def channel_not_found_handler(
        _request: Request, exc: ChannelNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(MessageNotFoundError)
    async def message_not_found_handler(
        _request: Request, exc: MessageNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(BoardNotFoundError)
    async def board_not_found_handler(
        _request: Request, exc: BoardNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(BoardListNotFoundError)
    async def board_list_not_found_handler(
        _request: Request, exc: BoardListNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(CardNotFoundError)
    async def card_not_found_handler(
        _request: Request, exc: CardNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(DocumentNotFoundError)
    async def document_not_found_handler(
        _request: Request, exc: DocumentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(DocumentBlockNotFoundError)
    async def document_block_not_found_handler(
        _request: Request, exc: DocumentBlockNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.message},
        )

    @app.exception_handler(WorkspaceAccessDeniedError)
    async def workspace_access_denied_handler(
        _request: Request, exc: WorkspaceAccessDeniedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.message},
        )

    @app.exception_handler(ChannelAccessDeniedError)
    async def channel_access_denied_handler(
        _request: Request, exc: ChannelAccessDeniedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.message},
        )

    @app.exception_handler(InsufficientPermissionError)
    async def insufficient_permission_handler(
        _request: Request, exc: InsufficientPermissionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.message},
        )

    @app.exception_handler(CannotRemoveOwnerError)
    async def cannot_remove_owner_handler(
        _request: Request, exc: CannotRemoveOwnerError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": exc.message},
        )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": exc.message},
        )
