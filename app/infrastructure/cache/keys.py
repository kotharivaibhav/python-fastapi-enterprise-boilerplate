"""
Namespaced cache key builders.

Node.js equivalent: a `cacheKeys` module that centralizes key strings.

Why centralize keys?
- Prevents typos (`user:123` vs `users:123`)
- Enforces namespace prefix (multi-tenant / multi-env isolation)
- Makes invalidation grep-able in code review
"""

import uuid


class CacheKeys:
    """Build consistent, namespaced Redis keys."""

    def __init__(self, prefix: str) -> None:
        self._prefix = prefix

    def _key(self, *parts: str) -> str:
        return ":".join((self._prefix, *parts))

    def user(self, user_id: uuid.UUID) -> str:
        return self._key("user", str(user_id))

    def user_by_email(self, email: str) -> str:
        return self._key("user", "email", email.lower())

    def workspace(self, workspace_id: uuid.UUID) -> str:
        return self._key("workspace", str(workspace_id))

    def workspace_members(self, workspace_id: uuid.UUID) -> str:
        return self._key("workspace", str(workspace_id), "members")

    def refresh_token(self, token: str) -> str:
        return self._key("auth", "refresh", token)

    def token_blacklist(self, jti: str) -> str:
        return self._key("auth", "blacklist", jti)

    def rate_limit(self, identifier: str, window_start: int) -> str:
        return self._key("ratelimit", identifier, str(window_start))

    def user_pattern(self, user_id: uuid.UUID) -> str:
        """Pattern for deleting all keys related to a user."""
        return self._key("user", str(user_id), "*")
