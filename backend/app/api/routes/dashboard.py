"""Rotas REST para a tela inicial Visao Geral (Dashboard)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.schemas.dashboard import DashboardSummaryResponse
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Visão Geral"])
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Resumo de onboarding, funil Kanban, prazos e melhores vagas",
)
async def get_dashboard_summary(session: DbSession) -> DashboardSummaryResponse:
    """Retorna os indicadores consolidados da tela inicial Visao Geral."""
    return await dashboard_service.get_dashboard_summary(session)
