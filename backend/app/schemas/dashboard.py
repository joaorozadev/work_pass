"""Schemas Pydantic v2 para a tela inicial Visao Geral (Dashboard)."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ApplicationStatus, JobSource, WorkModel


class OnboardingChecklistStatus(BaseModel):
    """Estado de progresso dos primeiros passos do usuario na plataforma."""

    has_master_profile: bool = False
    has_ai_provider_configured: bool = False
    has_collected_jobs: bool = False
    has_tailored_resume: bool = False
    has_kanban_application: bool = False
    has_imap_configured: bool = False
    completed_steps: int = Field(default=0, ge=0)
    total_steps: int = Field(default=5, ge=1)


class FunnelMetricsSummary(BaseModel):
    """Metricas agregadas do funil de candidaturas do Kanban."""

    total_applications: int = Field(default=0, ge=0)
    active_applications: int = Field(default=0, ge=0)
    interviews_count: int = Field(default=0, ge=0)
    offers_count: int = Field(default=0, ge=0)
    response_rate_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    upcoming_deadlines_count: int = Field(default=0, ge=0)
    overdue_deadlines_count: int = Field(default=0, ge=0)


class DashboardUpcomingDeadline(BaseModel):
    """Item resumido de prazo futuro ou atrasado para exibicao no Dashboard."""

    application_id: uuid.UUID
    company_name: str
    role_title: str
    status: ApplicationStatus
    next_action_date: datetime
    is_overdue: bool = False
    master_profile_name: str | None = None


class DashboardTopJob(BaseModel):
    """Vaga recente de maior compatibilidade ATS exibida na Visao Geral."""

    id: uuid.UUID
    title: str
    company_name: str
    location: str | None = None
    work_model: WorkModel
    ats_score: int = Field(ge=0, le=100)
    source: JobSource
    is_saved_application: bool = False


class DashboardSummaryResponse(BaseModel):
    """Resumo consolidado para a pagina inicial Visao Geral."""

    onboarding: OnboardingChecklistStatus
    funnel: FunnelMetricsSummary
    upcoming_deadlines: list[DashboardUpcomingDeadline] = Field(default_factory=list)
    top_jobs: list[DashboardTopJob] = Field(default_factory=list)
    profiles_count: int = Field(default=0, ge=0)
    active_ai_providers_count: int = Field(default=0, ge=0)
