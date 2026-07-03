"""V1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.routes import auth, boards, channels, documents, health, workspaces

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(workspaces.router)
api_v1_router.include_router(channels.router)
api_v1_router.include_router(boards.router)
api_v1_router.include_router(documents.router)
