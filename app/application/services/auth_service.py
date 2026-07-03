"""
Authentication use cases — signup, login, refresh, logout.

Node.js equivalent: AuthService class in NestJS with injected UserRepository.

Business logic lives HERE, not in routes.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.task_dispatcher import TaskDispatcherProtocol
from app.application.interfaces.user_repository import UserRepositoryProtocol
from app.core.config import Settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    verify_password,
)
from app.domain.entities.user import User
from app.domain.enums.role import Role
from app.domain.exceptions import (
    InactiveUserError,
    InvalidCredentialsError,
    InvalidTokenError,
    TokenRevokedError,
    UserAlreadyExistsError,
)
from app.infrastructure.cache.service import CacheService
from app.infrastructure.database.models.user import UserModel
from app.infrastructure.database.repositories.user_repository import UserRepository
from app.infrastructure.tasks.noop import NoOpTaskDispatcher


@dataclass(frozen=True, slots=True)
class TokenPair:
    """Access + refresh token bundle returned on login/register/refresh."""

    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "bearer"


class AuthService:
    """
    Orchestrates authentication workflows.

    Dependencies injected via constructor — testable without FastAPI.
    """

    def __init__(
        self,
        settings: Settings,
        cache: CacheService,
        user_repository: UserRepositoryProtocol | None = None,
        task_dispatcher: TaskDispatcherProtocol | None = None,
    ) -> None:
        self._settings = settings
        self._cache = cache
        self._users = user_repository or UserRepository()
        self._tasks = task_dispatcher or NoOpTaskDispatcher()

    async def register(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
        full_name: str,
    ) -> tuple[User, TokenPair]:
        """Create a new user account and issue tokens."""
        if await self._users.email_exists(session, email):
            raise UserAlreadyExistsError("An account with this email already exists")

        hashed = hash_password(password)
        user = await self._users.create(
            session,
            email=email,
            hashed_password=hashed,
            full_name=full_name,
        )
        tokens = await self._issue_tokens(user)
        await self._cache_user(user)
        self._tasks.enqueue_welcome_email(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
        )
        return user, tokens

    async def login(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
    ) -> TokenPair:
        """Authenticate with email/password and issue tokens."""
        credentials = await self._get_user_with_password(session, email)
        if credentials is None:
            raise InvalidCredentialsError("Invalid email or password")

        user, hashed_password = credentials
        if not verify_password(password, hashed_password):
            raise InvalidCredentialsError("Invalid email or password")

        if not user.is_active:
            raise InactiveUserError("This account has been deactivated")

        tokens = await self._issue_tokens(user)
        await self._cache_user(user)
        return tokens

    async def refresh_tokens(
        self,
        session: AsyncSession,
        *,
        refresh_token: str,
    ) -> TokenPair:
        """Rotate refresh token and issue a new access token."""
        key = self._cache.keys.refresh_token(refresh_token)
        user_id_raw = await self._cache.get(key)
        if user_id_raw is None:
            raise InvalidTokenError("Invalid or expired refresh token")

        await self._cache.delete(key)

        user = await self._users.get_by_id(session, UUID(str(user_id_raw)))
        if user is None or not user.is_active:
            raise InvalidTokenError("Invalid or expired refresh token")

        return await self._issue_tokens(user)

    async def logout(
        self,
        *,
        access_token: str,
        refresh_token: str | None = None,
    ) -> None:
        """Revoke access token (blacklist) and delete refresh token."""
        payload = decode_access_token(access_token, self._settings)
        jti = payload["jti"]
        exp_timestamp = payload["exp"]
        ttl = max(int(exp_timestamp - datetime.now(UTC).timestamp()), 1)

        await self._cache.set(self._cache.keys.token_blacklist(jti), True, ttl=ttl)

        if refresh_token:
            await self._cache.delete(self._cache.keys.refresh_token(refresh_token))

    async def get_current_user(self, session: AsyncSession, access_token: str) -> User:
        """Validate access token and return the authenticated user."""
        payload = decode_access_token(access_token, self._settings)
        jti = payload["jti"]

        if await self._cache.get(self._cache.keys.token_blacklist(jti)) is not None:
            raise TokenRevokedError("Token has been revoked")

        user_id = UUID(payload["sub"])
        cached = await self._cache.get(self._cache.keys.user(user_id))
        if cached is not None:
            return self._user_from_cache(cached)

        user = await self._users.get_by_id(session, user_id)
        if user is None:
            raise InvalidTokenError("User not found")
        if not user.is_active:
            raise InactiveUserError("This account has been deactivated")

        await self._cache_user(user)
        return user

    async def _issue_tokens(self, user: User) -> TokenPair:
        access_token, _jti, expires_in = create_access_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            settings=self._settings,
        )
        refresh_token = generate_refresh_token()
        refresh_ttl = self._settings.jwt_refresh_expire_days * 86_400

        await self._cache.set(
            self._cache.keys.refresh_token(refresh_token),
            str(user.id),
            ttl=refresh_ttl,
        )

        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in,
        )

    async def _cache_user(self, user: User) -> None:
        await self._cache.set(
            self._cache.keys.user(user.id),
            {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
                "role": user.role.value,
                "created_at": user.created_at.isoformat(),
            },
        )

    async def _get_user_with_password(
        self,
        session: AsyncSession,
        email: str,
    ) -> tuple[User, str] | None:
        """Internal: fetch user entity and password hash for credential check."""
        result = await session.execute(
            select(UserModel).where(UserModel.email == email.lower())
        )
        model = result.scalar_one_or_none()
        if model is None:
            return None
        return UserRepository._to_entity(model), model.hashed_password

    @staticmethod
    def _user_from_cache(cached: dict[str, object]) -> User:
        return User(
            id=UUID(str(cached["id"])),
            email=str(cached["email"]),
            full_name=str(cached["full_name"]),
            is_active=bool(cached["is_active"]),
            is_verified=bool(cached["is_verified"]),
            role=Role(str(cached["role"])),
            created_at=datetime.fromisoformat(str(cached["created_at"])),
        )
