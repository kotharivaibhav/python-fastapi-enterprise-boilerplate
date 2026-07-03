"""
Password hashing and JWT utilities.

Node.js equivalents:
  - bcrypt.hash / bcrypt.compare
  - jsonwebtoken.sign / jsonwebtoken.verify
"""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import Settings
from app.domain.enums.role import Role
from app.domain.exceptions import InvalidTokenError


def hash_password(password: str) -> str:
    """
    Hash a plaintext password with bcrypt.

    Security: bcrypt is intentionally slow (cost factor) to resist brute force.
    Never store or log the plaintext password.
    """
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Constant-time password comparison via bcrypt."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def create_access_token(
    *,
    user_id: uuid.UUID,
    email: str,
    role: Role,
    settings: Settings,
) -> tuple[str, str, int]:
    """
    Create a short-lived JWT access token.

    Returns: (token, jti, expires_in_seconds)
    jti (JWT ID) enables per-token revocation via Redis blacklist.
    """
    jti = str(uuid.uuid4())
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_expire_minutes)
    expires_in = settings.jwt_access_expire_minutes * 60

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "role": role.value,
        "jti": jti,
        "type": "access",
        "exp": expire,
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_in


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """
    Decode and validate a JWT access token.

    Raises InvalidTokenError on expiry, bad signature, or wrong token type.
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid or expired access token") from exc

    if payload.get("type") != "access":
        raise InvalidTokenError("Invalid token type")

    return payload


def generate_refresh_token() -> str:
    """
    Create a cryptographically secure opaque refresh token.

    Opaque tokens (not JWTs) are stored server-side — revocable instantly.
    Node.js equivalent: crypto.randomBytes(32).toString('hex')
    """
    return secrets.token_urlsafe(32)
