"""Servicos de agregacao leve para a tela inicial Visao Geral (Dashboard)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, timedelta

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only, selectinload

from app.core.config import settings
from app.models.application import Application
from app.models.base import utc_now
from app.models.enums import ApplicationStatus
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.models.tailored_resume import TailoredResume
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    DashboardTopJob,
    DashboardUpcomingDeadline,
    FunnelMetricsSummary,
    OnboardingChecklistStatus,
)
from app.services import llm_router

logger = logging.getLogger("workpass.dashboard")

_CLOSED_STATUSES = (ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN)
_INTERVIEW_STATUSES = (ApplicationStatus.INTERVIEW, ApplicationStatus.TECHNICAL_TEST)
_ADVANCED_STATUSES = (
    ApplicationStatus.SCREENING,
    ApplicationStatus.TECHNICAL_TEST,
    ApplicationStatus.INTERVIEW,
    ApplicationStatus.OFFER,
)
_SENT_PLUS_STATUSES = (
    ApplicationStatus.APPLIED,
    ApplicationStatus.SCREENING,
    ApplicationStatus.TECHNICAL_TEST,
    ApplicationStatus.INTERVIEW,
    ApplicationStatus.OFFER,
    ApplicationStatus.REJECTED,
    ApplicationStatus.WITHDRAWN,
)


async def _resolve_active_ai_providers_count() -> int:
    """Conta provedores gratuitos prontos (Gemini/Groq configurados ou Ollama acessivel)."""
    try:
        status_resp = await asyncio.wait_for(
            llm_router.get_llm_providers_status(),
            timeout=2.5,
        )
        active_count = 0
        for item in status_resp.providers:
            if item.provider == "ollama":
                if item.reachable is True:
                    active_count += 1
            elif item.configured:
                active_count += 1
        return active_count
    except Exception as exc:
        logger.debug("Fallback para settings ao consultar provedores de IA: %s", exc)
        count = 0
        if settings.gemini_api_key.strip():
            count += 1
        if settings.groq_api_key.strip():
            count += 1
        return count


async def get_dashboard_summary(session: AsyncSession) -> DashboardSummaryResponse:
    """Consolida checklist de onboarding, funil Kanban, prazos e melhores vagas."""
    profiles_count = int(
        (await session.execute(select(func.count(MasterProfile.id)))).scalar_one()
    )
    jobs_count = int((await session.execute(select(func.count(JobPosting.id)))).scalar_one())
    tailored_resumes_count = int(
        (await session.execute(select(func.count(TailoredResume.id)))).scalar_one()
    )

    now = utc_now()
    seven_days_later = now + timedelta(days=7)

    funnel_stmt = select(
        func.count(Application.id).label("total_applications"),
        func.count(case((Application.status.notin_(_CLOSED_STATUSES), 1))).label(
            "active_applications"
        ),
        func.count(case((Application.status.in_(_INTERVIEW_STATUSES), 1))).label(
            "interviews_count"
        ),
        func.count(case((Application.status == ApplicationStatus.OFFER, 1))).label(
            "offers_count"
        ),
        func.count(case((Application.status.in_(_ADVANCED_STATUSES), 1))).label(
            "advanced_count"
        ),
        func.count(case((Application.status.in_(_SENT_PLUS_STATUSES), 1))).label(
            "sent_plus_count"
        ),
        func.count(
            case(
                (
                    and_(
                        Application.status.notin_(_CLOSED_STATUSES),
                        Application.next_action_date.is_not(None),
                        Application.next_action_date >= now,
                        Application.next_action_date <= seven_days_later,
                    ),
                    1,
                )
            )
        ).label("upcoming_deadlines_count"),
        func.count(
            case(
                (
                    and_(
                        Application.status.notin_(_CLOSED_STATUSES),
                        Application.next_action_date.is_not(None),
                        Application.next_action_date < now,
                    ),
                    1,
                )
            )
        ).label("overdue_deadlines_count"),
    )
    funnel_row = (await session.execute(funnel_stmt)).one()

    total_applications = int(funnel_row.total_applications or 0)
    active_applications = int(funnel_row.active_applications or 0)
    interviews_count = int(funnel_row.interviews_count or 0)
    offers_count = int(funnel_row.offers_count or 0)
    advanced_count = int(funnel_row.advanced_count or 0)
    sent_plus_count = int(funnel_row.sent_plus_count or 0)
    upcoming_deadlines_count = int(funnel_row.upcoming_deadlines_count or 0)
    overdue_deadlines_count = int(funnel_row.overdue_deadlines_count or 0)

    response_rate_pct = (
        round((advanced_count / sent_plus_count) * 100.0, 1) if sent_plus_count > 0 else 0.0
    )

    deadlines_stmt = (
        select(Application)
        .where(
            Application.status.notin_(_CLOSED_STATUSES),
            Application.next_action_date.is_not(None),
        )
        .options(
            load_only(
                Application.id,
                Application.master_profile_id,
                Application.company_name,
                Application.role_title,
                Application.status,
                Application.next_action_date,
            ),
            selectinload(Application.master_profile).load_only(
                MasterProfile.id,
                MasterProfile.profile_name,
            ),
        )
        .order_by(Application.next_action_date.asc(), Application.created_at.asc())
        .limit(5)
        .execution_options(populate_existing=True)
    )
    deadline_apps = list((await session.execute(deadlines_stmt)).scalars().all())
    upcoming_deadlines: list[DashboardUpcomingDeadline] = []
    for app in deadline_apps:
        deadline_dt = app.next_action_date
        if deadline_dt is None:
            continue
        if deadline_dt.tzinfo is None:
            deadline_dt = deadline_dt.replace(tzinfo=UTC)
        upcoming_deadlines.append(
            DashboardUpcomingDeadline(
                application_id=app.id,
                company_name=app.company_name,
                role_title=app.role_title,
                status=app.status,
                next_action_date=deadline_dt,
                is_overdue=deadline_dt < now,
                master_profile_name=(
                    app.master_profile.profile_name if app.master_profile is not None else None
                ),
            )
        )

    top_jobs_stmt = (
        select(
            JobPosting.id,
            JobPosting.title,
            JobPosting.company_name,
            JobPosting.location,
            JobPosting.work_model,
            JobPosting.ats_score,
            JobPosting.source,
        )
        .where(JobPosting.is_hidden.is_(False))
        .order_by(JobPosting.ats_score.desc(), JobPosting.scraped_at.desc())
        .limit(5)
    )
    top_job_rows = (await session.execute(top_jobs_stmt)).all()
    top_job_ids = [row.id for row in top_job_rows]
    saved_job_ids: set[uuid.UUID] = set()
    if top_job_ids:
        saved_res = await session.execute(
            select(Application.job_posting_id)
            .where(Application.job_posting_id.in_(top_job_ids))
            .distinct()
        )
        saved_job_ids = {job_id for job_id in saved_res.scalars().all() if job_id is not None}

    top_jobs = [
        DashboardTopJob(
            id=row.id,
            title=row.title,
            company_name=row.company_name,
            location=row.location,
            work_model=row.work_model,
            ats_score=max(0, min(100, int(row.ats_score))),
            source=row.source,
            is_saved_application=row.id in saved_job_ids,
        )
        for row in top_job_rows
    ]

    active_ai_providers_count = await _resolve_active_ai_providers_count()
    has_master_profile = profiles_count > 0
    has_ai_provider_configured = active_ai_providers_count > 0
    has_collected_jobs = jobs_count > 0
    has_tailored_resume = tailored_resumes_count > 0
    has_kanban_application = total_applications > 0
    has_imap_configured = bool(
        settings.imap_enabled
        or (settings.imap_user.strip() and settings.imap_app_password.strip())
    )
    completed_steps = sum(
        (
            has_master_profile,
            has_ai_provider_configured,
            has_collected_jobs,
            has_tailored_resume,
            has_kanban_application,
        )
    )

    return DashboardSummaryResponse(
        onboarding=OnboardingChecklistStatus(
            has_master_profile=has_master_profile,
            has_ai_provider_configured=has_ai_provider_configured,
            has_collected_jobs=has_collected_jobs,
            has_tailored_resume=has_tailored_resume,
            has_kanban_application=has_kanban_application,
            has_imap_configured=has_imap_configured,
            completed_steps=completed_steps,
            total_steps=5,
        ),
        funnel=FunnelMetricsSummary(
            total_applications=total_applications,
            active_applications=active_applications,
            interviews_count=interviews_count,
            offers_count=offers_count,
            response_rate_pct=response_rate_pct,
            upcoming_deadlines_count=upcoming_deadlines_count,
            overdue_deadlines_count=overdue_deadlines_count,
        ),
        upcoming_deadlines=upcoming_deadlines,
        top_jobs=top_jobs,
        profiles_count=profiles_count,
        active_ai_providers_count=active_ai_providers_count,
    )
