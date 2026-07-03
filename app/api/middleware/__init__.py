"""HTTP middleware: request ID, rate limiting, security headers."""

from app.api.middleware.setup import register_middleware

__all__ = ["register_middleware"]

