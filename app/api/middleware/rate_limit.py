"""
Rate limiting middleware — Redis fixed-window per client IP.

Node.js equivalent: express-rate-limit with rate-limit-redis.
"""

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.api.middleware.request_context import _client_ip
from app.core.config import Settings
from app.core.constants import REQUEST_ID_HEADER
from app.core.logging import get_logger
from app.infrastructure.cache.rate_limiter import RateLimiter

logger = get_logger(__name__)

_EXEMPT_SUFFIXES = ("/health", "/ready", "/metrics")


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests that exceed the configured rate limit."""

    def __init__(self, app, settings: Settings) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._settings = settings

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if not self._settings.rate_limit_enabled:
            return await call_next(request)

        if request.url.path.endswith(_EXEMPT_SUFFIXES):
            return await call_next(request)

        cache_manager = getattr(request.app.state, "cache_manager", None)
        if cache_manager is None:
            return await call_next(request)

        limiter = RateLimiter(cache_manager.client, self._settings)
        client_ip = _client_ip(request)
        allowed, remaining, retry_after = await limiter.is_allowed(client_ip)

        if not allowed:
            request_id = getattr(request.state, "request_id", "unknown")
            logger.warning(
                "rate_limit_exceeded",
                client_ip=client_ip,
                limit=limiter.limit,
                window_seconds=limiter.window_seconds,
            )
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."},
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limiter.limit),
                    "X-RateLimit-Remaining": "0",
                    REQUEST_ID_HEADER: request_id,
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limiter.limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
