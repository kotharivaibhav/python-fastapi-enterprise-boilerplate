"""Register HTTP middleware stack."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware.rate_limit import RateLimitMiddleware
from app.api.middleware.request_context import RequestContextMiddleware
from app.api.middleware.security_headers import SecurityHeadersMiddleware
from app.core.config import Settings


def register_middleware(app: FastAPI, settings: Settings) -> None:
    """
    Register middleware in correct order.

    Starlette executes the LAST added middleware FIRST on incoming requests.

    Request flow:
        RequestContext → RateLimit → SecurityHeaders → CORS → route handler

    Response flow (reverse):
        route handler → CORS → SecurityHeaders → RateLimit → RequestContext
    """
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware, settings=settings)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(RequestContextMiddleware)
