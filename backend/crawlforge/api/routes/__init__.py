"""API route modules."""

from fastapi import APIRouter

from crawlforge.api.routes import analytics, health, jobs, proxies

api_router = APIRouter()
api_router.include_router(health.router)

v1_router = APIRouter(
    prefix="/api/v1",
)
v1_router.include_router(jobs.router)
v1_router.include_router(proxies.router)
v1_router.include_router(analytics.router)

api_router.include_router(v1_router)
