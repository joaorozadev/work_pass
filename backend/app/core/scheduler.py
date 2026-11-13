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
from app.schemas.job_posting import (
    CollectorStatusResponse,
    JobCollectReport,
    JobCollectRequest,
)
from app.services.collectors.orchestrator import collect_and_persist_jobs

logger = logging.getLogger("workpass.scheduler")

SCRAPE_JOB_ID = "scrape_br_jobs"


@dataclass
class _CollectorRuntimeState:
    is_running: bool = False
    last_run_at: datetime | None = None
    last_report: JobCollectReport | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


runtime_state = _CollectorRuntimeState()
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
                search_terms=list(settings.default_search_terms),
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


def start_scheduler() -> None:
    """Inicializa APScheduler caso habilitado nas configuracoes."""
    if not settings.scheduler_enabled:
        return
    if not scheduler.running:
        interval_hours = max(1, settings.scrape_sync_interval_hours)
        scheduler.add_job(
            _scheduled_scrape_job,
            trigger=IntervalTrigger(hours=interval_hours),
            id=SCRAPE_JOB_ID,
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
        scheduler.start()


def shutdown_scheduler() -> None:
    """Encerra o APScheduler graciosamente no desligamento da API."""
    if scheduler.running:
        scheduler.shutdown(wait=False)


def get_collector_status() -> CollectorStatusResponse:
    """Retorna estado atual do agendador e resumo da ultima execucao."""
    next_run: datetime | None = None
    if scheduler.running:
        job = scheduler.get_job(SCRAPE_JOB_ID)
        if job is not None and job.next_run_time is not None:
            next_run = job.next_run_time.astimezone(UTC)

    return CollectorStatusResponse(
        scheduler_enabled=settings.scheduler_enabled,
        interval_hours=settings.scrape_sync_interval_hours,
        is_running=runtime_state.is_running,
        last_run_at=runtime_state.last_run_at,
        next_run_at=next_run,
        last_report=runtime_state.last_report,
    )
