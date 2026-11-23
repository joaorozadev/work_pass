"""Rotas REST para o Radar de Vagas, coleta Brasil e Score ATS deterministico."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.scheduler import get_collector_status, run_collection_with_tracking
from app.models.enums import JobSource, WorkModel
from app.schemas.job_posting import (
    CollectorStatusResponse,
    JobCollectReport,
    JobCollectRequest,
    JobListResponse,
    JobManualCaptureRequest,
    JobPostingRead,
    JobRescoreRequest,
    JobRescoreResponse,
    JobSaveApplicationResponse,
    JobVisibilityUpdate,
)
from app.services import job_service

router = APIRouter(prefix="/jobs", tags=["Radar de Vagas"])
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "",
    response_model=JobListResponse,
    summary="Listar vagas ranqueadas por Score ATS",
)
async def list_jobs_endpoint(
    session: DbSession,
    source: Annotated[JobSource | None, Query()] = None,
    work_model: Annotated[WorkModel | None, Query()] = None,
    seniority: Annotated[str | None, Query(max_length=80)] = None,
    state: Annotated[str | None, Query(max_length=4)] = None,
    posted_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    saved_status: Annotated[job_service.JobSavedFilter, Query()] = "all",
    has_salary: Annotated[bool, Query()] = False,
    sort_by: Annotated[job_service.JobSortBy, Query()] = "score_desc",
    min_score: Annotated[int, Query(ge=0, le=100)] = 0,
    search: Annotated[str | None, Query(max_length=200)] = None,
    include_hidden: Annotated[bool, Query()] = False,
    profile_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobListResponse:
    """Lista vagas com filtros BR, busca full-text e comparacao opcional por Perfil Mestre."""
    return await job_service.list_jobs(
        session,
        source=source,
        work_model=work_model,
        seniority=seniority,
        state=state,
        posted_days=posted_days,
        saved_status=saved_status,
        has_salary=has_salary,
        sort_by=sort_by,
        min_score=min_score,
        search=search,
        include_hidden=include_hidden,
        profile_id=profile_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/collector-status",
    response_model=CollectorStatusResponse,
    summary="Consultar status do agendador APScheduler e ultima coleta",
)
async def collector_status_endpoint() -> CollectorStatusResponse:
    """Retorna situacao atual da coleta periodica e o ultimo relatorio em memoria."""
    return get_collector_status()


@router.post(
    "/collect",
    response_model=JobCollectReport,
    summary="Disparar busca multi-fonte Brasil agora",
)
async def collect_jobs_endpoint(
    payload: JobCollectRequest,
    session: DbSession,
) -> JobCollectReport:
    """Executa coletores Gupy/JobSpy/Programathor/Vagas/InHire e salva vagas pontuadas."""
    return await run_collection_with_tracking(session, payload)


@router.post(
    "/capture",
    response_model=JobPostingRead,
    status_code=status.HTTP_201_CREATED,
    summary="Capturar vaga manualmente via link ou texto colado",
)
async def capture_manual_job_endpoint(
    payload: JobManualCaptureRequest,
    session: DbSession,
) -> JobPostingRead:
    """Extrai vaga de URL publica ou texto colado e calcula Score ATS deterministico."""
    return await job_service.capture_and_persist_manual_job(session, payload)


@router.post(
    "/rescore",
    response_model=JobRescoreResponse,
    summary="Recalcular Score ATS persistido contra um Perfil Mestre",
)
async def rescore_jobs_endpoint(
    payload: JobRescoreRequest,
    session: DbSession,
) -> JobRescoreResponse:
    """Atualiza ats_score e ats_breakdown de todas as vagas usando Python deterministico."""
    return await job_service.rescore_all_jobs(session, payload.profile_id)


@router.get(
    "/{job_id}",
    response_model=JobPostingRead,
    summary="Detalhar uma vaga e seu breakdown ATS",
)
async def get_job_detail_endpoint(
    job_id: uuid.UUID,
    session: DbSession,
    profile_id: Annotated[uuid.UUID | None, Query()] = None,
) -> JobPostingRead:
    """Retorna os detalhes completos de uma vaga e a auditoria do Score ATS."""
    return await job_service.get_job_detail(session, job_id, profile_id=profile_id)


@router.patch(
    "/{job_id}",
    response_model=JobPostingRead,
    summary="Ocultar ou restaurar vaga no Radar",
)
async def patch_job_visibility_endpoint(
    job_id: uuid.UUID,
    payload: JobVisibilityUpdate,
    session: DbSession,
) -> JobPostingRead:
    """Atualiza is_hidden para ocultar ou reexibir uma vaga no Radar."""
    return await job_service.update_job_visibility(session, job_id, payload.is_hidden)


@router.post(
    "/{job_id}/save-application",
    response_model=JobSaveApplicationResponse,
    summary="Salvar vaga na coluna Salva do Kanban",
)
async def save_job_to_application_endpoint(
    job_id: uuid.UUID,
    session: DbSession,
    profile_id: Annotated[uuid.UUID | None, Query()] = None,
) -> JobSaveApplicationResponse:
    """Cria card na tabela applications (status SAVED) vinculado a vaga."""
    return await job_service.save_job_to_application(
        session,
        job_id,
        profile_id=profile_id,
    )
