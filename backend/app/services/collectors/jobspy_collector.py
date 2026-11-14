"""Wrapper assincrono para python-jobspy (LinkedIn BR, Indeed BR, Glassdoor BR)."""

from __future__ import annotations

import asyncio
from typing import Any

import pandas as pd
from jobspy import scrape_jobs

from app.models.enums import JobSource, WorkModel
from app.services.ats_scorer import infer_seniority, infer_work_model
from app.services.collectors.base import CollectedJob, clean_html_text, parse_utc_datetime
from app.services.collectors.deduplicator import strip_accents_lower

_SOURCE_TO_JOBSPY_SITE: dict[JobSource, str] = {
    JobSource.LINKEDIN: "linkedin",
    JobSource.INDEED: "indeed",
    JobSource.GLASSDOOR: "glassdoor",
}

_JOBSPY_SITE_TO_SOURCE: dict[str, JobSource] = {
    "linkedin": JobSource.LINKEDIN,
    "indeed": JobSource.INDEED,
    "glassdoor": JobSource.GLASSDOOR,
}


def _safe_str(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return "" if text.lower() in {"nan", "none", "nat"} else text


def _normalize_brazil_location(location: str | None) -> str:
    """Garante uso de 'Brazil' quando 'Brasil' e informado (evita fallback US no LinkedIn)."""
    cleaned = (location or "Brazil").strip()
    if strip_accents_lower(cleaned) in {"brasil", "brazil", ""}:
        return "Brazil"
    return cleaned


def _format_salary_range(row: dict[str, Any]) -> str | None:
    min_val = row.get("min_amount")
    max_val = row.get("max_amount")
    currency = _safe_str(row.get("currency")) or "BRL"
    interval = _safe_str(row.get("interval"))

    def _valid_num(val: Any) -> float | None:
        if val is None:
            return None
        try:
            if pd.isna(val):
                return None
            num = float(val)
            return num if num > 0 else None
        except (TypeError, ValueError):
            return None

    low = _valid_num(min_val)
    high = _valid_num(max_val)
    if low is None and high is None:
        return None
    if low is not None and high is not None:
        base = f"{currency} {low:,.0f} - {high:,.0f}"
    else:
        val = low if low is not None else high
        base = f"{currency} {val:,.0f}"
    return f"{base} ({interval})" if interval else base


def dataframe_to_collected_jobs(
    df: pd.DataFrame,
    fallback_source: JobSource,
) -> list[CollectedJob]:
    """Converte DataFrame retornado pelo JobSpy para lista de CollectedJob."""
    if df is None or df.empty:
        return []

    records = df.to_dict(orient="records")
    results: list[CollectedJob] = []
    for row in records:
        title = _safe_str(row.get("title"))
        job_url = _safe_str(row.get("job_url")) or _safe_str(row.get("job_url_direct"))
        if not title or not job_url:
            continue

        site_key = _safe_str(row.get("site")).lower()
        source = _JOBSPY_SITE_TO_SOURCE.get(site_key, fallback_source)
        company = _safe_str(row.get("company")) or "Empresa Confidencial"
        location = _safe_str(row.get("location")) or None
        raw_desc = _safe_str(row.get("description"))
        description = clean_html_text(raw_desc) if raw_desc else f"{title} - {company}"

        is_remote_flag = bool(row.get("is_remote")) if not pd.isna(row.get("is_remote")) else False
        work_model = (
            WorkModel.REMOTE
            if is_remote_flag
            else infer_work_model(f"{title}\n{location or ''}\n{description}")
        )

        ext_id = _safe_str(row.get("id")) or None
        results.append(
            CollectedJob(
                source=source,
                external_id=ext_id,
                title=title,
                company_name=company,
                location=location,
                work_model=work_model,
                seniority=infer_seniority(title, description),
                salary_range=_format_salary_range(row),
                url=job_url,
                description_raw=description,
                published_at=parse_utc_datetime(row.get("date_posted")),
            )
        )
    return results


async def collect_jobspy_source(
    *,
    source: JobSource,
    search_terms: list[str],
    location: str = "Brazil",
    results_per_term: int = 10,
    work_model: WorkModel | None = None,
) -> list[CollectedJob]:
    """Executa coleta via JobSpy em thread separada para um portal especifico."""
    site_name = _SOURCE_TO_JOBSPY_SITE.get(source)
    if site_name is None:
        raise ValueError(f"Fonte nao suportada pelo JobSpy: {source}")

    normalized_loc = _normalize_brazil_location(location)
    is_remote = True if work_model == WorkModel.REMOTE else False
    collected: list[CollectedJob] = []
    seen_urls: set[str] = set()
    term_errors: list[Exception] = []

    for idx, term in enumerate(search_terms):
        if idx > 0:
            await asyncio.sleep(0.5)

        try:
            df = await asyncio.to_thread(
                scrape_jobs,
                site_name=[site_name],
                search_term=term,
                location=normalized_loc,
                country_indeed="Brazil",
                is_remote=is_remote,
                results_wanted=results_per_term,
                fetch_description=True,
                description_format="markdown",
                verbose=0,
            )
            parsed_jobs = await asyncio.to_thread(
                dataframe_to_collected_jobs, df, fallback_source=source
            )
        except Exception as exc:
            term_errors.append(exc)
            continue

        for job in parsed_jobs:
            if job.url not in seen_urls:
                seen_urls.add(job.url)
                collected.append(job)

    if not collected and term_errors:
        raise term_errors[0]

    return collected
