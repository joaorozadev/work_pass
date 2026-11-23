"""Servicos de consulta, pontuacao multi-perfil e salvamento de vagas no Radar."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any, Literal

from fastapi import HTTPException, status
from sqlalchemy import and_, func, not_, or_, select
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


JobSavedFilter = Literal["all", "saved", "unsaved"]
JobSortBy = Literal["score_desc", "recent_desc", "company_asc"]

BRAZIL_STATE_PATTERNS: dict[str, str] = {
    "AC": r"acre|rio branco",
    "AL": r"alagoas|macei[oó]",
    "AP": r"amap[aá]|macap[aá]",
    "AM": r"amazonas|manaus",
    "BA": r"bahia|salvador|feira de santana|lauro de freitas|vit[oó]ria da conquista",
    "CE": r"cear[aá]|fortaleza|juazeiro do norte|sobral",
    "DF": r"distrito federal|bras[ií]lia|[aá]guas claras|taguatinga",
    "ES": r"esp[ií]rito santo|vit[oó]ria(?!\s+d[aeo]\s)|vila velha|cariacica|linhares|guarapari",
    "GO": r"goi[aá]s|goi[aâ]nia|an[aá]polis|aparecida de goi[aâ]nia",
    "MA": r"maranh[aã]o|s[aã]o lu[ií]s|imperatriz",
    "MT": r"mato grosso|cuiab[aá]|v[aá]rzea grande|rondon[oó]polis|sinop",
    "MS": r"mato grosso do sul|campo grande|dourados",
    "MG": (
        r"minas gerais|belo horizonte|uberl[aâ]ndia|juiz de fora|contagem|"
        r"betim|nova lima|santa rita do sapuca[ií]|itajub[aá]|montes claros"
    ),
    "PA": r"par[á]|estado do par[aá]|bel[eé]m|ananindeua|santar[eé]m|marab[aá]",
    "PB": r"para[ií]ba|jo[aã]o pessoa|campina grande",
    "PR": (
        r"paran[aá]|curitiba|londrina|maring[aá]|ponta grossa|"
        r"cascavel|foz do igua[cç]u|s[aã]o jos[eé] dos pinhais"
    ),
    "PE": r"pernambuco|recife|olinda|jaboat[aã]o|caruaru",
    "PI": r"piau[ií]|teresina|parna[ií]ba",
    "RJ": (
        r"rio de janeiro|niter[oó]i|duque de caxias|petr[oó]polis|"
        r"volta redonda|campos dos goytacazes|s[aã]o gon[cç]alo|nova igua[cç]u"
    ),
    "RN": r"rio grande do norte|natal|mossor[oó]",
    "RS": (
        r"rio grande do sul|porto alegre|caxias do sul|pelotas|"
        r"canoas|santa maria|s[aã]o leopoldo|novo hamburgo"
    ),
    "RO": r"rond[oô]nia|porto velho|ji-paran[aá]",
    "RR": r"roraima|boa vista",
    "SC": (
        r"santa catarina|florian[oó]polis|joinville|blumenau|"
        r"itaja[ií]|chapec[oó]|crici[uú]ma|palho[cç]a|balne[aá]rio cambori[uú]"
    ),
    "SP": (
        r"s[aã]o paulo|campinas|barueri|osasco|alphaville|"
        r"s[aã]o jos[eé] dos campos|santo andr[eé]|s[aã]o bernardo|"
        r"s[aã]o caetano|guarulhos|sorocaba|ribeir[aã]o preto|"
        r"jundia[ií]|piracicaba|bauru|santos"
    ),
    "SE": r"sergipe|aracaju",
    "TO": r"tocantins|palmas|aragua[ií]na",
}


def _escape_like(term: str) -> str:
    """Escapa caracteres curinga para consultas LIKE/ILIKE seguras."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def normalize_brazil_state(state: str | None) -> str | None:
    """Normaliza e valida sigla de UF brasileira para filtro do Radar."""
    if not state or not state.strip():
        return None
    normalized = state.strip().upper()
    if normalized not in BRAZIL_STATE_PATTERNS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"UF invalida para filtro do Radar: '{state}'. "
                "Informe uma sigla brasileira valida (ex.: SP, RJ, MG)."
            ),
        )
    return normalized


def _build_state_filter_clause(uf: str):
    """Constroi filtro regex por UF evitando falsos positivos como 'Spring' ou 'to'."""
    uf_upper_regex = rf"(^|[^a-zA-ZÀ-ÿ]){uf}($|[^a-zA-ZÀ-ÿ])"
    uf_delim_regex = rf"(^|[-,/(\[]\s*){uf}($|[\s,)/\]-])"
    place_regex = rf"(^|[^a-zA-ZÀ-ÿ])({BRAZIL_STATE_PATTERNS[uf]})($|[^a-zA-ZÀ-ÿ])"

    place_match = JobPosting.location.op("~*")(place_regex)
    if uf == "MT":
        place_match = and_(
            place_match,
            not_(JobPosting.location.op("~*")(r"mato grosso do sul")),
        )

    return and_(
        JobPosting.location.is_not(None),
        or_(
            JobPosting.location.op("~")(uf_upper_regex),
            JobPosting.location.op("~*")(uf_delim_regex),
            place_match,
        ),
    )


def _apply_base_filters(
    stmt,
    *,
    source: JobSource | None,
    work_model: WorkModel | None,
    seniority: str | None,
    state: str | None,
    posted_days: int | None,
    saved_status: JobSavedFilter,
    has_salary: bool,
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
        escaped_seniority = _escape_like(seniority.strip())
        stmt = stmt.where(JobPosting.seniority.ilike(f"%{escaped_seniority}%", escape="\\"))
    if state is not None:
        stmt = stmt.where(_build_state_filter_clause(state))
    if posted_days is not None:
        cutoff = utc_now() - timedelta(days=posted_days)
        effective_date = func.coalesce(JobPosting.published_at, JobPosting.scraped_at)
        stmt = stmt.where(effective_date >= cutoff)
    if saved_status != "all":
        saved_job_ids_subq = select(Application.job_posting_id).where(
            Application.job_posting_id.is_not(None)
        )
        if saved_status == "saved":
            stmt = stmt.where(JobPosting.id.in_(saved_job_ids_subq))
        else:
            stmt = stmt.where(JobPosting.id.not_in(saved_job_ids_subq))
    if has_salary:
        stmt = stmt.where(
            JobPosting.salary_range.is_not(None),
            func.length(func.trim(JobPosting.salary_range)) > 0,
        )
    if search and search.strip():
        term = search.strip()
        like_pattern = f"%{_escape_like(term)}%"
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
                JobPosting.title.ilike(like_pattern, escape="\\"),
                JobPosting.company_name.ilike(like_pattern, escape="\\"),
            )
        )
    return stmt


async def list_jobs(
    session: AsyncSession,
    *,
    source: JobSource | None = None,
    work_model: WorkModel | None = None,
    seniority: str | None = None,
    state: str | None = None,
    posted_days: int | None = None,
    saved_status: JobSavedFilter = "all",
    has_salary: bool = False,
    sort_by: JobSortBy = "score_desc",
    min_score: int = 0,
    search: str | None = None,
    include_hidden: bool = False,
    profile_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> JobListResponse:
    """Lista vagas ranqueadas por Score ATS (persistido ou comparado dinamicamente por perfil)."""
    normalized_state = normalize_brazil_state(state)

    override_profile: MasterProfile | None = None
    if profile_id is not None:
        override_profile = await resolve_target_profile(session, profile_id)
    default_profile = override_profile or await resolve_target_profile(session, None)

    base_stmt = _apply_base_filters(
        select(JobPosting),
        source=source,
        work_model=work_model,
        seniority=seniority,
        state=normalized_state,
        posted_days=posted_days,
        saved_status=saved_status,
        has_salary=has_salary,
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

        if sort_by == "recent_desc":
            scored_rows.sort(
                key=lambda item: (item[1].published_at or item[1].scraped_at, item[0]),
                reverse=True,
            )
        elif sort_by == "company_asc":
            scored_rows.sort(
                key=lambda item: (
                    (item[1].company_name or "").strip().lower(),
                    -item[0],
                )
            )
        else:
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

    if sort_by == "recent_desc":
        order_clauses = (
            func.coalesce(JobPosting.published_at, JobPosting.scraped_at).desc(),
            JobPosting.ats_score.desc(),
        )
    elif sort_by == "company_asc":
        order_clauses = (
            func.lower(JobPosting.company_name).asc(),
            JobPosting.ats_score.desc(),
            JobPosting.scraped_at.desc(),
        )
    else:
        order_clauses = (JobPosting.ats_score.desc(), JobPosting.scraped_at.desc())

    paged_stmt = base_stmt.order_by(*order_clauses).limit(limit).offset(offset)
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
    profile_id: uuid.UUID | None = None,
    *,
    master_profile_id: uuid.UUID | None = None,
) -> JobSaveApplicationResponse:
    """Cria (ou reutiliza) card na coluna SAVED do Kanban vinculado a vaga."""
    job = await get_job_entity_or_404(session, job_id)
    requested_profile_id = profile_id if profile_id is not None else master_profile_id
    resolved_profile_id: uuid.UUID | None = None
    if requested_profile_id is not None:
        profile = await resolve_target_profile(session, requested_profile_id)
        resolved_profile_id = profile.id if profile is not None else None

    existing_stmt = (
        select(Application)
        .where(Application.job_posting_id == job.id)
        .order_by(Application.created_at.desc())
        .limit(1)
    )
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        if existing.master_profile_id is None and resolved_profile_id is not None:
            existing.master_profile_id = resolved_profile_id
            await session.commit()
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
        master_profile_id=resolved_profile_id,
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
            if existing.master_profile_id is None and resolved_profile_id is not None:
                existing.master_profile_id = resolved_profile_id
                await session.commit()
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
