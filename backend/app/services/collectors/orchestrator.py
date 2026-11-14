"""Orquestrador multi-fonte: executa coletores em paralelo, deduplica, pontua e persiste."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.base import utc_now
from app.models.enums import JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.schemas.job_posting import (
    JobCollectReport,
    JobCollectRequest,
    SourceCollectSummary,
)
from app.services.ats_scorer import (
    ProfileScoringContext,
    build_profile_scoring_context,
    extract_job_keywords,
    infer_seniority,
    score_job_against_profile,
)
from app.services.collectors.base import CollectedJob
from app.services.collectors.br_portals_collector import (
    collect_inhire_jobs,
    collect_programathor_jobs,
    collect_vagas_com_jobs,
)
from app.services.collectors.deduplicator import compute_dedup_hash
from app.services.collectors.gupy_collector import collect_gupy_jobs
from app.services.collectors.jobspy_collector import collect_jobspy_source
from app.services.master_profile_service import get_master_profile_or_404


async def resolve_target_profile(
    session: AsyncSession,
    profile_id: Any = None,
) -> MasterProfile | None:
    """Seleciona o Perfil Mestre solicitado ou cai para o perfil padrao/primeiro."""
    if profile_id is not None:
        return await get_master_profile_or_404(session, profile_id)

    stmt = (
        select(MasterProfile)
        .order_by(MasterProfile.is_default.desc(), MasterProfile.updated_at.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def _run_source_collector(
    *,
    source: JobSource,
    search_terms: list[str],
    location: str,
    results_per_source: int,
    work_model: WorkModel | None,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> list[CollectedJob]:
    if source == JobSource.GUPY:
        return await collect_gupy_jobs(
            search_terms=search_terms,
            results_per_term=results_per_source,
            work_model=work_model,
            transport=http_transport,
        )
    if source in {JobSource.LINKEDIN, JobSource.INDEED, JobSource.GLASSDOOR}:
        return await collect_jobspy_source(
            source=source,
            search_terms=search_terms,
            location=location,
            results_per_term=results_per_source,
            work_model=work_model,
        )
    if source == JobSource.PROGRAMATHOR:
        return await collect_programathor_jobs(
            search_terms=search_terms,
            results_per_term=results_per_source,
            work_model=work_model,
            transport=http_transport,
        )
    if source == JobSource.VAGAS_COM:
        return await collect_vagas_com_jobs(
            search_terms=search_terms,
            results_per_term=results_per_source,
            work_model=work_model,
            transport=http_transport,
        )
    if source == JobSource.INHIRE:
        return await collect_inhire_jobs(
            search_terms=search_terms,
            results_per_term=results_per_source,
            work_model=work_model,
            transport=http_transport,
        )
    return []


def _build_job_posting_entity(
    *,
    job: CollectedJob,
    dedup_hash: str,
    profile: MasterProfile | None,
    scraped_at: datetime,
    profile_context: ProfileScoringContext | None = None,
) -> JobPosting:
    """Constroi ORM JobPosting com palavras-chave e Score ATS deterministico."""
    keywords = extract_job_keywords(job.title, job.description_raw)
    score, breakdown, keywords = score_job_against_profile(
        title=job.title,
        description_raw=job.description_raw,
        profile=profile,
        preextracted_keywords=keywords,
        profile_context=profile_context,
    )
    return JobPosting(
        external_id=job.external_id,
        dedup_hash=dedup_hash,
        source=job.source,
        title=job.title[:255],
        company_name=job.company_name[:255],
        location=job.location[:200] if job.location else None,
        work_model=job.work_model,
        seniority=job.seniority or infer_seniority(job.title, job.description_raw),
        salary_range=job.salary_range[:160] if job.salary_range else None,
        url=job.url,
        description_raw=job.description_raw,
        extracted_keywords=keywords,
        ats_score=score,
        ats_breakdown=breakdown,
        is_hidden=False,
        scraped_at=scraped_at,
        published_at=job.published_at,
    )


async def persist_collected_job(
    *,
    session: AsyncSession,
    job: CollectedJob,
    profile: MasterProfile | None,
    scraped_at: datetime | None = None,
) -> tuple[JobPosting, bool]:
    """Persiste uma vaga (captura manual ou unitaria), reutilizando se dedup_hash ja existir."""
    dedup_hash = compute_dedup_hash(
        company_name=job.company_name,
        title=job.title,
        url=job.url,
        location=job.location,
    )
    existing_stmt = select(JobPosting).where(JobPosting.dedup_hash == dedup_hash)
    existing = (await session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        return existing, False

    entity = _build_job_posting_entity(
        job=job,
        dedup_hash=dedup_hash,
        profile=profile,
        scraped_at=scraped_at or utc_now(),
    )
    try:
        async with session.begin_nested():
            session.add(entity)
            await session.flush()
        return entity, True
    except IntegrityError:
        existing_after = (await session.execute(existing_stmt)).scalar_one_or_none()
        if existing_after is not None:
            return existing_after, False
        raise


async def collect_and_persist_jobs(
    *,
    session: AsyncSession,
    request: JobCollectRequest,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> JobCollectReport:
    """Executa todos os coletores solicitados em paralelo com isolamento de falhas."""
    started_at = utc_now()
    search_terms = [t.strip() for t in request.search_terms if t.strip()] or list(
        settings.default_search_terms
    )
    sources = [src for src in request.sources if src != JobSource.MANUAL_URL]
    profile = await resolve_target_profile(session, request.profile_id)
    profile_ctx = build_profile_scoring_context(profile) if profile is not None else None

    tasks = [
        _run_source_collector(
            source=src,
            search_terms=search_terms,
            location=request.location,
            results_per_source=request.results_per_source,
            work_model=request.work_model,
            http_transport=http_transport,
        )
        for src in sources
    ]
    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    # Mapeia todos os hashes candidatos antes para consultar o Postgres em 1 unica query
    source_jobs: list[tuple[JobSource, list[CollectedJob], str | None]] = []
    candidate_hashes: set[str] = set()

    for src, result in zip(sources, raw_results, strict=True):
        if isinstance(result, BaseException):
            source_jobs.append((src, [], f"{type(result).__name__}: {result}"))
            continue
        for job in result:
            candidate_hashes.add(
                compute_dedup_hash(
                    company_name=job.company_name,
                    title=job.title,
                    url=job.url,
                    location=job.location,
                )
            )
        source_jobs.append((src, result, None))

    existing_hashes: set[str] = set()
    if candidate_hashes:
        hash_rows = await session.execute(
            select(JobPosting.dedup_hash).where(JobPosting.dedup_hash.in_(candidate_hashes))
        )
        existing_hashes = set(hash_rows.scalars().all())

    now = utc_now()
    seen_in_run = set(existing_hashes)
    summaries: list[SourceCollectSummary] = []
    new_entities: list[JobPosting] = []
    total_fetched = 0
    total_inserted = 0
    total_dups = 0

    for src, jobs, error_msg in source_jobs:
        if error_msg is not None:
            summaries.append(SourceCollectSummary(source=src, error=error_msg))
            continue

        fetched_count = len(jobs)
        inserted_count = 0
        dup_count = 0

        for job in jobs:
            if request.work_model is not None and job.work_model != request.work_model:
                continue
            d_hash = compute_dedup_hash(
                company_name=job.company_name,
                title=job.title,
                url=job.url,
                location=job.location,
            )
            if d_hash in seen_in_run:
                dup_count += 1
                continue
            seen_in_run.add(d_hash)
            new_entities.append(
                _build_job_posting_entity(
                    job=job,
                    dedup_hash=d_hash,
                    profile=profile,
                    scraped_at=now,
                    profile_context=profile_ctx,
                )
            )
            inserted_count += 1

        total_fetched += fetched_count
        total_inserted += inserted_count
        total_dups += dup_count
        summaries.append(
            SourceCollectSummary(
                source=src,
                fetched=fetched_count,
                inserted=inserted_count,
                duplicates_skipped=dup_count,
            )
        )

    if new_entities:
        session.add_all(new_entities)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            # Fallback resiliente em corrida concorrente de dedup_hash
            persisted_by_source: dict[JobSource, int] = {}
            skipped_by_source: dict[JobSource, int] = {}
            for entity in new_entities:
                try:
                    async with session.begin_nested():
                        session.add(entity)
                        await session.flush()
                    persisted_by_source[entity.source] = (
                        persisted_by_source.get(entity.source, 0) + 1
                    )
                except IntegrityError:
                    skipped_by_source[entity.source] = skipped_by_source.get(entity.source, 0) + 1
            await session.commit()
            total_inserted = sum(persisted_by_source.values())
            total_dups = sum(s.duplicates_skipped for s in summaries) + sum(
                skipped_by_source.values()
            )
            for summary in summaries:
                if summary.error is None:
                    conflict_skips = skipped_by_source.get(summary.source, 0)
                    summary.inserted = max(0, summary.inserted - conflict_skips)
                    summary.duplicates_skipped += conflict_skips

    finished_at = utc_now()
    return JobCollectReport(
        started_at=started_at,
        finished_at=finished_at,
        total_fetched=total_fetched,
        total_inserted=total_inserted,
        total_duplicates_skipped=total_dups,
        sources=summaries,
    )
