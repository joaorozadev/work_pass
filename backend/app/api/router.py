"""Agregador de routers da versao v1 da API."""

from fastapi import APIRouter

from app.api.routes.applications import router as applications_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.emails import router as emails_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.master_profiles import router as master_profiles_router
from app.api.routes.settings import router as settings_router
from app.api.routes.tailor import router as tailor_router

api_router = APIRouter()
api_router.include_router(dashboard_router)
api_router.include_router(master_profiles_router)
api_router.include_router(jobs_router)
api_router.include_router(tailor_router)
api_router.include_router(applications_router)
api_router.include_router(emails_router)
api_router.include_router(settings_router)
