"""Servicos de consulta, pontuacao multi-perfil e salvamento de vagas no Radar."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.base import utc_now
from app.models.enums import ApplicationStatus, JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.schemas.job_posting import (
    JobListResponse,
    JobManualCaptureRequest,
    JobPostingRead,
    JobRescoreResponse,
    JobSaveApplicationResponse,
)
from app.services.application_service import append_status_transition
from app.services.ats_scorer import (
    ProfileScoringContext,
    build_profile_scoring_context,
    score_job_against_profile,
)
from app.services.collectors.orchestrator import (
    persist_collected_job,
    resolve_target_profile,
)
from app.services.collectors.url_extractor import capture_manual_job


async def _get_saved_application_map(
    session: AsyncSession,
    job_ids: list[uuid.UUID],
) -> dict[uuid.UUID, uuid.UUID]:
    """Mapeia job_posting_id -> application.id mais recente sem lazy loading."""
    if not job_ids:
        return {}
    stmt = (
        select(Application.job_posting_id, Application.id)
        .where(Application.job_posting_id.in_(job_ids))
        .order_by(Application.created_at.desc())
    )
    rows = await session.execute(stmt)
    mapping: dict[uuid.UUID, uuid.UUID] = {}
    for job_posting_id, app_id in rows.all():
        if job_posting_id is not None and job_posting_id not in mapping:
            mapping[job_posting_id] = app_id
    return mapping


def _to_job_read(
    job: JobPosting,
    app_map: dict[uuid.UUID, uuid.UUID],
    override_profile: MasterProfile | None = None,
    override_profile_ctx: ProfileScoringContext | None = None,
    precomputed_score: tuple[int, dict[str, Any]] | None = None,
) -> JobPostingRead:
    app_id = app_map.get(job.id)
    if precomputed_score is not None:
        score, breakdown = precomputed_score
    elif override_profile is not None or override_profile_ctx is not None:
        score, breakdown, _ = score_job_against_profile(
            title=job.title,
            description_raw=job.description_raw,
            profile=override_profile,
            preextracted_keywords=job.extracted_keywords or None,
            profile_context=override_profile_ctx,
        )
    else:
        score = job.ats_score
        breakdown = dict(job.ats_breakdown or {})

    return JobPostingRead(
        id=job.id,
        external_id=job.external_id,
        dedup_hash=job.dedup_hash,
        source=job.source,
        title=job.title,
        company_name=job.company_name,
        location=job.location,
        work_model=job.work_model,
        seniority=job.seniority,
        salary_range=job.salary_range,
        url=job.url,
        description_raw=job.description_raw,
        extracted_keywords=dict(job.extracted_keywords or {}),
        ats_score=score,
        ats_breakdown=breakdown,
        is_hidden=job.is_hidden,
        scraped_at=job.scraped_at,
        published_at=job.published_at,
        is_saved_application=app_id is not None,
        application_id=app_id,
    )


def _apply_base_filters(
    stmt,
    *,
    source: JobSource | None,
    work_model: WorkModel | None,
    seniority: str | None,
    search: str | None,
    include_hidden: bool,
):
    if not include_hidden:
        stmt = stmt.where(JobPosting.is_hidden.is_(False))
    if source is not None:
        stmt = stmt.where(JobPosting.source == source)
    if work_model is not None:
        stmt = stmt.where(JobPosting.work_model == work_model)
    if seniority and seniority.strip():
        stmt = stmt.where(JobPosting.seniority.ilike(f"%{seniority.strip()}%"))
    if search and search.strip():
        term = search.strip()
        like_pattern = f"%{term}%"
        fts_vector = func.to_tsvector(
            "portuguese",
            func.coalesce(JobPosting.title, "")
            + " "
            + func.coalesce(JobPosting.description_raw, ""),
        )
        fts_query = func.plainto_tsquery("portuguese", term)
        stmt = stmt.where(
            or_(
                fts_vector.op("@@")(fts_query),
                JobPosting.title.ilike(like_pattern),
                JobPosting.company_name.ilike(like_pattern),
            )
        )
    return stmt


async def list_jobs(
    session: AsyncSession,
    *,
    source: JobSource | None = None,
    work_model: WorkModel | None = None,
    seniority: str | None = None,
    min_score: int = 0,
    search: str | None = None,
    include_hidden: bool = False,
    profile_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> JobListResponse:
    """Lista vagas ranqueadas por Score ATS (persistido ou comparado dinamicamente por perfil)."""
    override_profile: MasterProfile | None = None
    if profile_id is not None:
        override_profile = await resolve_target_profile(session, profile_id)
    default_profile = override_profile or await resolve_target_profile(session, None)

    base_stmt = _apply_base_filters(
        select(JobPosting),
        source=source,
        work_model=work_model,
        seniority=seniority,
        search=search,
        include_hidden=include_hidden,
    )

    # Recalcula em memoria se houver profile_id para comparar Backend vs Dados sem alterar DB
    if override_profile is not None:
        profile_ctx = build_profile_scoring_context(override_profile)
        rows = list((await session.execute(base_stmt)).scalars().all())
        scored_rows: list[tuple[int, JobPosting, dict[str, Any]]] = []
        for row in rows:
            score, breakdown, _ = score_job_against_profile(
                title=row.title,
                description_raw=row.description_raw,
                profile=override_profile,
                preextracted_keywords=row.extracted_keywords or None,
                profile_context=profile_ctx,
            )
            if score >= min_score:
                scored_rows.append((score, row, breakdown))
        scored_rows.sort(key=lambda item: (item[0], item[1].scraped_at), reverse=True)
        total_filtered = len(scored_rows)
        paged_scored = scored_rows[offset : offset + limit]
        app_map = await _get_saved_application_map(
            session, [row.id for _, row, _ in paged_scored]
        )
        paginated = [
            _to_job_read(row, app_map, precomputed_score=(score, breakdown))
            for score, row, breakdown in paged_scored
        ]
        return JobListResponse(
            items=paginated,
            total=total_filtered,
            evaluated_profile_id=override_profile.id,
            evaluated_profile_name=override_profile.profile_name,
        )

    if min_score > 0:
        base_stmt = base_stmt.where(JobPosting.ats_score >= min_score)

    count_stmt = select(func.count()).select_from(base_stmt.subquery())
    total = int((await session.execute(count_stmt)).scalar_one())

    paged_stmt = (
        base_stmt.order_by(JobPosting.ats_score.desc(), JobPosting.scraped_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = list((await session.execute(paged_stmt)).scalars().all())
    app_map = await _get_saved_application_map(session, [row.id for row in rows])
    items = [_to_job_read(row, app_map) for row in rows]

    return JobListResponse(
        items=items,
        total=total,
        evaluated_profile_id=default_profile.id if default_profile else None,
        evaluated_profile_name=default_profile.profile_name if default_profile else None,
    )


async def get_job_entity_or_404(session: AsyncSession, job_id: uuid.UUID) -> JobPosting:
    """Busca entidade JobPosting ou levanta HTTP 404 em PT-BR."""
    job = await session.get(JobPosting, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vaga nao encontrada.",
        )
    return job


async def get_job_detail(
    session: AsyncSession,
    job_id: uuid.UUID,
    profile_id: uuid.UUID | None = None,
) -> JobPostingRead:
    """Retorna detalhe completo da vaga e breakdown ATS opcionalmente recalculado por perfil."""
    job = await get_job_entity_or_404(session, job_id)
    override_profile = await resolve_target_profile(session, profile_id) if profile_id else None
    app_map = await _get_saved_application_map(session, [job.id])
    return _to_job_read(job, app_map, override_profile=override_profile)


async def capture_and_persist_manual_job(
    session: AsyncSession,
    payload: JobManualCaptureRequest,
) -> JobPostingRead:
    """Extrai vaga manual por link/texto, calcula Score ATS e salva no banco."""
    collected = await capture_manual_job(payload)
    profile = await resolve_target_profile(session, payload.profile_id)
    entity, _ = await persist_collected_job(session=session, job=collected, profile=profile)
    await session.commit()
    await session.refresh(entity)
    app_map = await _get_saved_application_map(session, [entity.id])
    return _to_job_read(entity, app_map)


async def update_job_visibility(
    session: AsyncSession,
    job_id: uuid.UUID,
    is_hidden: bool,
) -> JobPostingRead:
    """Oculta ou restaura uma vaga no Radar de Vagas."""
    job = await get_job_entity_or_404(session, job_id)
    job.is_hidden = is_hidden
    await session.commit()
    await session.refresh(job)
    app_map = await _get_saved_application_map(session, [job.id])
    return _to_job_read(job, app_map)


async def rescore_all_jobs(
    session: AsyncSession,
    profile_id: uuid.UUID | None = None,
) -> JobRescoreResponse:
    """Recalcula deterministicamente Score ATS de todas as vagas contra o perfil escolhido."""
    profile = await resolve_target_profile(session, profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cadastre ao menos um Perfil Mestre antes de recalcular o Score ATS.",
        )

    profile_ctx = build_profile_scoring_context(profile)
    rows = list((await session.execute(select(JobPosting))).scalars().all())
    for job in rows:
        score, breakdown, keywords = score_job_against_profile(
            title=job.title,
            description_raw=job.description_raw,
            profile=profile,
            preextracted_keywords=job.extracted_keywords or None,
            profile_context=profile_ctx,
        )
        job.ats_score = score
        job.ats_breakdown = breakdown
        job.extracted_keywords = keywords

    await session.commit()
    return JobRescoreResponse(
        updated_count=len(rows),
        profile_id=profile.id,
        profile_name=profile.profile_name,
    )


async def save_job_to_application(
    session: AsyncSession,
    job_id: uuid.UUID,
) -> JobSaveApplicationResponse:
    """Cria (ou reutiliza) card na coluna SAVED do Kanban vinculado a vaga."""
    job = await get_job_entity_or_404(session, job_id)

    existing_stmt = (
        select(Application)
        .where(Application.job_posting_id == job.id)
        .order_by(Application.created_at.desc())
        .limit(1)
    )
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        return JobSaveApplicationResponse(
            application_id=existing.id,
            job_posting_id=job.id,
            status=existing.status,
            already_existed=True,
        )

    pos_stmt = select(func.coalesce(func.max(Application.board_position), -1)).where(
        Application.status == ApplicationStatus.SAVED
    )
    next_position = int((await session.execute(pos_stmt)).scalar_one()) + 1

    now = utc_now()
    application = Application(
        job_posting_id=job.id,
        company_name=job.company_name,
        role_title=job.title,
        job_url=job.url,
        platform=job.source.value,
        status=ApplicationStatus.SAVED,
        board_position=next_position,
        created_at=now,
        last_status_change_at=now,
        status_history=[],
    )
    append_status_transition(
        application,
        to_status=ApplicationStatus.SAVED,
        source="radar",
        note="Vaga salva a partir do Radar de Vagas.",
        changed_at=now,
        from_status_override=None,
    )
    session.add(application)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        existing = (await session.execute(existing_stmt)).scalar_one_or_none()
        if existing is not None:
            return JobSaveApplicationResponse(
                application_id=existing.id,
                job_posting_id=job.id,
                status=existing.status,
                already_existed=True,
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflito ao salvar candidatura no Kanban. Tente novamente.",
        ) from exc
    await session.refresh(application)

    return JobSaveApplicationResponse(
        application_id=application.id,
        job_posting_id=job.id,
        status=application.status,
        already_existed=False,
    )
