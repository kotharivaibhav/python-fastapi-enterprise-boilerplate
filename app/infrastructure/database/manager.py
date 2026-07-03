"""
Database engine lifecycle manager.

Node.js equivalent: a `pg.Pool` wrapper with connect/disconnect hooks.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _create_engine(settings: Settings) -> AsyncEngine:
    """Create async engine with environment-appropriate pool settings."""
    if settings.database_url.startswith("sqlite"):
        # StaticPool keeps a single in-memory SQLite database for tests
        return create_async_engine(
            settings.database_url,
            echo=settings.database_echo,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

    return create_async_engine(
        settings.database_url,
        echo=settings.database_echo,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_pre_ping=True,
    )


class DatabaseManager:
    """
    Owns the async engine and session factory.

    Why a class instead of module-level globals?
    - Testability: each app instance gets its own manager
    - Explicit lifecycle (connect on startup, dispose on shutdown)
    - No hidden global state (avoids the Node.js anti-pattern of global db pool)
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine: AsyncEngine = _create_engine(settings)
        self._session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        return self._session_factory

    async def connect(self) -> None:
        """Verify database connectivity at startup (fail fast)."""
        async with self._engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        logger.info("database_connected", url=self._safe_url())

    async def disconnect(self) -> None:
        """Drain connection pool on shutdown."""
        await self._engine.dispose()
        logger.info("database_disconnected")

    async def health_check(self) -> bool:
        """Lightweight ping for readiness probes."""
        try:
            async with self._engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
            return True
        except Exception:
            logger.exception("database_health_check_failed")
            return False

    def _safe_url(self) -> str:
        """Log URL without password."""
        return self._settings.database_url.split("@")[-1]
