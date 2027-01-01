from fastapi import APIRouter

from app.api.v1 import analyses, analytics, meta, projects, settings

api_v1_router = APIRouter(prefix="/v1")
api_v1_router.include_router(meta.router)
api_v1_router.include_router(analyses.router)
api_v1_router.include_router(projects.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(settings.router)

