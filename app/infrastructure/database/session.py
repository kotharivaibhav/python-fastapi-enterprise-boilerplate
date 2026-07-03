"""
Database session dependency for FastAPI routes.

Node.js equivalent: `req.db` injected via middleware, but typed and per-request.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.manager import DatabaseManager


async def get_db_session(
    db_manager: DatabaseManager,
) -> AsyncGenerator[AsyncSession]:
    """
    Yield a database session per request with auto commit/rollback.

    Python concept: async generator (async def + yield).
    Node.js equivalent: middleware that opens a transaction and commits on success.

    Flow:
        1. Open session
        2. yield to route handler
        3. commit on success OR rollback on exception
        4. session auto-closes (context manager)
    """
    async with db_manager.session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
