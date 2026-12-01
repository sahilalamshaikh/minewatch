from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    boundaries,
    diagnostics,
    jobs,
    monitoring,
    observations,
    permissions,
    regions,
    reports,
    sites,
)

api_router = APIRouter()
api_router.include_router(analytics.router)
api_router.include_router(diagnostics.router)
api_router.include_router(regions.router)
api_router.include_router(sites.router)
api_router.include_router(boundaries.router)
api_router.include_router(permissions.router)
api_router.include_router(observations.router)
api_router.include_router(jobs.router)
api_router.include_router(monitoring.router)
api_router.include_router(reports.router)
