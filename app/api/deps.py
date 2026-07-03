"""
Shared FastAPI dependencies (Dependency Injection).

Node.js equivalent: Express middleware that attaches req.user, req.db, etc.
FastAPI uses `Depends()` — cleaner, testable, type-safe.
"""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.event_publisher import EventPublisherProtocol
from app.application.interfaces.task_dispatcher import TaskDispatcherProtocol
from app.application.services.auth_service import AuthService
from app.application.services.board_service import BoardService
from app.application.services.channel_service import ChannelService, MessageService
from app.application.services.document_service import DocumentService
from app.application.services.realtime_service import RealtimeService
from app.application.services.workspace_service import WorkspaceService
from app.core.config import Settings, get_settings
from app.domain.entities.user import User
from app.infrastructure.cache import CacheManager, CacheService
from app.infrastructure.database.manager import DatabaseManager
from app.infrastructure.database.session import get_db_session
from app.infrastructure.realtime import RealtimeManager
from app.infrastructure.realtime.noop import NoOpEventPublisher
from app.infrastructure.tasks.noop import NoOpTaskDispatcher

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_app_settings(request: Request) -> Settings:
    """
    Read settings from app state (set in create_app).

    Why not call get_settings() directly in routes?
    - Tests inject different Settings via create_app(settings=...)
    - Single cached env parse for production, overridable in tests
    """
    return request.app.state.settings


def get_request_id(request: Request) -> str:
    """Return the correlation ID bound by RequestContextMiddleware."""
    return getattr(request.state, "request_id", "unknown")


def get_db_manager(request: Request) -> DatabaseManager:
    """Return the database manager bound during application lifespan."""
    return request.app.state.db_manager


def get_cache_manager(request: Request) -> CacheManager:
    """Return the Redis manager bound during application lifespan."""
    return request.app.state.cache_manager


def get_cache_service(request: Request) -> CacheService:
    """Return the cache-aside service bound during application lifespan."""
    return request.app.state.cache_service


def get_realtime_manager(request: Request) -> RealtimeManager:
    """Return the real-time manager bound during application lifespan."""
    return request.app.state.realtime_manager


def get_event_publisher(request: Request) -> EventPublisherProtocol:
    """Return the event publisher (Redis in production, no-op in minimal tests)."""
    manager = getattr(request.app.state, "realtime_manager", None)
    if manager is None:
        return NoOpEventPublisher()
    return manager.publisher


def get_task_dispatcher(request: Request) -> TaskDispatcherProtocol:
    """Return the background task dispatcher bound during application lifespan."""
    return getattr(request.app.state, "task_dispatcher", NoOpTaskDispatcher())


def get_auth_service(request: Request) -> AuthService:
    """Factory for AuthService with settings and cache from app state."""
    return AuthService(
        settings=request.app.state.settings,
        cache=request.app.state.cache_service,
        task_dispatcher=get_task_dispatcher(request),
    )


def get_workspace_service(request: Request) -> WorkspaceService:
    """Factory for WorkspaceService with cache from app state."""
    return WorkspaceService(cache=request.app.state.cache_service)


def get_board_service(request: Request) -> BoardService:
    return BoardService(event_publisher=get_event_publisher(request))


def get_document_service(request: Request) -> DocumentService:
    return DocumentService(event_publisher=get_event_publisher(request))


def get_channel_service() -> ChannelService:
    return ChannelService()


def get_message_service(request: Request) -> MessageService:
    return MessageService(
        channel_service=ChannelService(),
        event_publisher=get_event_publisher(request),
        task_dispatcher=get_task_dispatcher(request),
    )


def get_realtime_service(request: Request) -> RealtimeService:
    """Return the real-time service bound during application lifespan."""
    return request.app.state.realtime_service


async def get_db(
    db_manager: Annotated[DatabaseManager, Depends(get_db_manager)],
) -> AsyncGenerator[AsyncSession]:
    """Inject an async SQLAlchemy session into route handlers."""
    async for session in get_db_session(db_manager):
        yield session


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Resolve JWT bearer token → authenticated domain User."""
    return await auth_service.get_current_user(db, token)


# Type aliases for injected dependencies
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
RequestIdDep = Annotated[str, Depends(get_request_id)]
DbManagerDep = Annotated[DatabaseManager, Depends(get_db_manager)]
DbSessionDep = Annotated[AsyncSession, Depends(get_db)]
CacheManagerDep = Annotated[CacheManager, Depends(get_cache_manager)]
CacheServiceDep = Annotated[CacheService, Depends(get_cache_service)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
WorkspaceServiceDep = Annotated[WorkspaceService, Depends(get_workspace_service)]
BoardServiceDep = Annotated[BoardService, Depends(get_board_service)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
ChannelServiceDep = Annotated[ChannelService, Depends(get_channel_service)]
MessageServiceDep = Annotated[MessageService, Depends(get_message_service)]
RealtimeServiceDep = Annotated[RealtimeService, Depends(get_realtime_service)]
OAuth2TokenDep = Annotated[str, Depends(oauth2_scheme)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]

__all__ = [
    "AuthServiceDep",
    "BoardServiceDep",
    "CacheManagerDep",
    "CacheServiceDep",
    "ChannelServiceDep",
    "CurrentUserDep",
    "DbManagerDep",
    "DbSessionDep",
    "DocumentServiceDep",
    "OAuth2TokenDep",
    "RequestIdDep",
    "SettingsDep",
    "get_app_settings",
    "get_auth_service",
    "get_board_service",
    "get_cache_manager",
    "get_cache_service",
    "get_current_user",
    "get_db",
    "get_db_manager",
    "get_document_service",
    "get_message_service",
    "get_realtime_manager",
    "get_realtime_service",
    "get_request_id",
    "get_settings",
    "get_workspace_service",
    "MessageServiceDep",
    "RealtimeServiceDep",
    "oauth2_scheme",
    "WorkspaceServiceDep",
]
