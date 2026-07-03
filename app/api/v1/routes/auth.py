"""
Authentication routes — thin presentation layer.

Node.js equivalent: auth.controller.ts that delegates to AuthService.
No business logic here. Only HTTP concerns: status codes, request parsing, response shaping.
"""

from fastapi import APIRouter, status

from app.api.deps import AuthServiceDep, CurrentUserDep, DbSessionDep, OAuth2TokenDep
from app.api.v1.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.application.services.auth_service import TokenPair
from app.domain.entities.user import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_token_response(tokens: TokenPair) -> TokenResponse:
    return TokenResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
    )


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        role=user.role,
        created_at=user.created_at,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new account",
)
async def register(
    body: RegisterRequest,
    db: DbSessionDep,
    auth_service: AuthServiceDep,
) -> AuthResponse:
    user, tokens = await auth_service.register(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
    )
    return AuthResponse(user=_to_user_response(user), tokens=_to_token_response(tokens))


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login with email and password",
)
async def login(
    body: LoginRequest,
    db: DbSessionDep,
    auth_service: AuthServiceDep,
) -> TokenResponse:
    tokens = await auth_service.login(db, email=body.email, password=body.password)
    return _to_token_response(tokens)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh(
    body: RefreshRequest,
    db: DbSessionDep,
    auth_service: AuthServiceDep,
) -> TokenResponse:
    tokens = await auth_service.refresh_tokens(db, refresh_token=body.refresh_token)
    return _to_token_response(tokens)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Logout and revoke tokens",
)
async def logout(
    body: LogoutRequest,
    token: OAuth2TokenDep,
    auth_service: AuthServiceDep,
) -> None:
    await auth_service.logout(access_token=token, refresh_token=body.refresh_token)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user",
)
async def me(current_user: CurrentUserDep) -> UserResponse:
    return _to_user_response(current_user)
