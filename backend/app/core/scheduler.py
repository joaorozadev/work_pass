"""Agendador APScheduler para coleta periodica de vagas BR e tracking de execucao."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.schemas.email_tracking import (
    EmailSyncReport,
    EmailSyncRequest,
    ImapSyncStatusResponse,
)
from app.schemas.job_posting import (
    CollectorStatusResponse,
    JobCollectReport,
    JobCollectRequest,
)
from app.services.collectors.orchestrator import collect_and_persist_jobs
from app.services.imap_tracker import sync_imap_emails

logger = logging.getLogger("workpass.scheduler")

SCRAPE_JOB_ID = "scrape_br_jobs"
IMAP_JOB_ID = "sync_imap_emails"


@dataclass
class _CollectorRuntimeState:
    is_running: bool = False
    last_run_at: datetime | None = None
    last_report: JobCollectReport | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@dataclass
class _ImapRuntimeState:
    is_running: bool = False
    last_run_at: datetime | None = None
    last_report: EmailSyncReport | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


runtime_state = _CollectorRuntimeState()
imap_runtime_state = _ImapRuntimeState()
scheduler = AsyncIOScheduler(timezone=UTC)


async def run_collection_with_tracking(
    session: AsyncSession,
    request: JobCollectRequest,
    *,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> JobCollectReport:
    """Executa coleta multi-fonte garantindo exclusao mutua e historico em memoria."""
    if runtime_state.lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ja existe uma coleta de vagas em andamento. Aguarde a conclusao.",
        )

    async with runtime_state.lock:
        runtime_state.is_running = True
        try:
            report = await collect_and_persist_jobs(
                session=session,
                request=request,
                http_transport=http_transport,
            )
            runtime_state.last_run_at = report.finished_at
            runtime_state.last_report = report
            return report
        finally:
            runtime_state.is_running = False


async def _scheduled_scrape_job() -> None:
    """Tarefa periodica disparada pelo APScheduler em background."""
    if runtime_state.lock.locked():
        logger.info("Coleta agendada ignorada pois ja ha execucao ativa.")
        return

    try:
        async with AsyncSessionLocal() as session:
            req = JobCollectRequest(
                search_terms=list(settings.default_search_terms)[:6],
                location=settings.default_search_country,
            )
            report = await run_collection_with_tracking(session, req)
            logger.info(
                "Coleta agendada finalizada: buscadas=%s inseridas=%s duplicadas=%s",
                report.total_fetched,
                report.total_inserted,
                report.total_duplicates_skipped,
            )
    except Exception:
        logger.exception("Falha nao tratada durante coleta agendada de vagas.")


def _configure_scheduler_jobs() -> None:
    interval_hours = max(1, settings.scrape_sync_interval_hours)
    if settings.scheduler_enabled:
        scheduler.add_job(
            _scheduled_scrape_job,
            trigger=IntervalTrigger(hours=interval_hours),
            id=SCRAPE_JOB_ID,
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
    elif scheduler.get_job(SCRAPE_JOB_ID) is not None:
        scheduler.remove_job(SCRAPE_JOB_ID)

    imap_ready = bool(
        settings.imap_enabled and settings.imap_user.strip() and settings.imap_app_password.strip()
    )
    if imap_ready:
        interval_minutes = max(5, settings.imap_sync_interval_minutes)
        scheduler.add_job(
            _scheduled_imap_sync_job,
            trigger=IntervalTrigger(minutes=interval_minutes),
            id=IMAP_JOB_ID,
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
    elif scheduler.get_job(IMAP_JOB_ID) is not None:
        scheduler.remove_job(IMAP_JOB_ID)


async def run_imap_sync_with_tracking(
    session: AsyncSession,
    request: EmailSyncRequest | None = None,
) -> EmailSyncReport:
    """Executa leitura IMAP somente leitura com exclusao mutua e registro em memoria."""
    if imap_runtime_state.lock.locked():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ja existe uma sincronizacao IMAP em andamento. Aguarde a conclusao.",
        )

    req = request or EmailSyncRequest()
    async with imap_runtime_state.lock:
        imap_runtime_state.is_running = True
        try:
            report = await sync_imap_emails(
                session=session,
                lookback_days=req.lookback_days,
                max_messages=req.max_messages,
            )
            imap_runtime_state.last_run_at = report.finished_at
            imap_runtime_state.last_report = report
            return report
        finally:
            imap_runtime_state.is_running = False


async def _scheduled_imap_sync_job() -> None:
    """Tarefa periodica do APScheduler para ler retornos de e-mail via IMAP."""
    if imap_runtime_state.lock.locked():
        logger.info("Sincronizacao IMAP agendada ignorada pois ja ha execucao ativa.")
        return

    try:
        async with AsyncSessionLocal() as session:
            report = await run_imap_sync_with_tracking(session)
            logger.info(
                "Sincronizacao IMAP finalizada: lidos=%s filtrados=%s classificados=%s",
                report.scanned_messages,
                report.privacy_filtered_skipped,
                report.classified_count,
            )
    except Exception:
        logger.exception("Falha nao tratada durante sincronizacao agendada IMAP.")


def start_scheduler() -> None:
    """Inicializa APScheduler caso habilitado nas configuracoes."""
    if not settings.scheduler_enabled and not settings.imap_enabled:
        return
    _configure_scheduler_jobs()
    if not scheduler.running:
        scheduler.start()


def reschedule_background_jobs() -> None:
    """Atualiza intervalos ou liga/desliga jobs do APScheduler apos alterar Configuracoes."""
    if not settings.scheduler_enabled and not settings.imap_enabled:
        if scheduler.running:
            _configure_scheduler_jobs()
        return
    if not scheduler.running:
        start_scheduler()
        return
    _configure_scheduler_jobs()


def shutdown_scheduler() -> None:
    """Encerra o APScheduler graciosamente no desligamento da API."""
    if scheduler.running:
        scheduler.shutdown(wait=False)


def _mask_email(raw_email: str) -> str | None:
    clean = raw_email.strip()
    if not clean or "@" not in clean:
        return None
    local, domain = clean.split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"


def get_collector_status() -> CollectorStatusResponse:
    """Retorna estado atual do agendador e resumo da ultima execucao."""
    next_run: datetime | None = None
    if scheduler.running:
        job = scheduler.get_job(SCRAPE_JOB_ID)
        if job is not None and job.next_run_time is not None:
            next_run = job.next_run_time.astimezone(UTC)

    return CollectorStatusResponse(
        scheduler_enabled=settings.scheduler_enabled,
        interval_hours=max(1, settings.scrape_sync_interval_hours),
        is_running=runtime_state.is_running,
        last_run_at=runtime_state.last_run_at,
        next_run_at=next_run,
        last_report=runtime_state.last_report,
    )


def get_imap_sync_status() -> ImapSyncStatusResponse:
    """Retorna estado atual da sincronizacao IMAP somente leitura."""
    next_run: datetime | None = None
    if scheduler.running:
        job = scheduler.get_job(IMAP_JOB_ID)
        if job is not None and job.next_run_time is not None:
            next_run = job.next_run_time.astimezone(UTC)

    imap_configured = bool(
        settings.imap_host.strip()
        and settings.imap_user.strip()
        and settings.imap_app_password.strip()
    )
    return ImapSyncStatusResponse(
        imap_enabled=settings.imap_enabled,
        imap_configured=imap_configured,
        imap_host=settings.imap_host,
        imap_port=settings.imap_port,
        imap_user_masked=_mask_email(settings.imap_user),
        sync_interval_minutes=max(5, settings.imap_sync_interval_minutes),
        is_running=imap_runtime_state.is_running,
        last_run_at=imap_runtime_state.last_run_at,
        next_run_at=next_run,
        last_report=imap_runtime_state.last_report,
    )
