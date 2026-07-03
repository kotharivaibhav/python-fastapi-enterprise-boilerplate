"""
Health check endpoints for load balancers and orchestrators.

Used by: Kubernetes liveness/readiness, Docker healthcheck, NGINX upstream checks.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import __version__
from app.api.deps import CacheManagerDep, DbManagerDep, SettingsDep

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Pydantic response model — auto-generates OpenAPI schema."""

    status: str = Field(examples=["ok"])
    version: str
    environment: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    status: str
    checks: dict[str, str]


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness probe",
    description="Returns 200 if the process is alive. Does NOT check dependencies.",
)
async def liveness(settings: SettingsDep) -> HealthResponse:
    """
    Liveness: "Is the process running?"

    Keep this lightweight — no DB/Redis calls.
    A failing liveness check causes Kubernetes to restart the pod.
    """
    return HealthResponse(
        status="ok",
        version=__version__,
        environment=settings.app_env.value,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description="Returns 200 when the app can accept traffic.",
    responses={503: {"description": "One or more dependencies are unavailable"}},
)
async def readiness(
    db_manager: DbManagerDep,
    cache_manager: CacheManagerDep,
    settings: SettingsDep,
) -> ReadinessResponse | JSONResponse:
    """
    Readiness: "Can this instance handle requests?"

    Checks PostgreSQL and Redis connectivity. Returns 503 if any dependency
    is down so the load balancer stops routing traffic to this instance.
    """
    db_ok = await db_manager.health_check()
    redis_ok = await cache_manager.health_check()

    checks = {
        "api": "ok",
        "database": "ok" if db_ok else "error",
        "redis": "ok" if redis_ok else "error",
        "metrics": "ok" if settings.metrics_enabled else "disabled",
    }

    if not db_ok or not redis_ok:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ReadinessResponse(status="degraded", checks=checks).model_dump(),
        )

    return ReadinessResponse(status="ok", checks=checks)
