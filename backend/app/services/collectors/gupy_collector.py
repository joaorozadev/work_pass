"""Coletor publico da Gupy via __NEXT_DATA__ e _next/data JSON (custo zero)."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup

from app.models.enums import JobSource, WorkModel
from app.services.ats_scorer import infer_seniority, infer_work_model
from app.services.collectors.base import (
    CollectedJob,
    build_httpx_client,
    clean_html_text,
    map_workplace_type,
    parse_utc_datetime,
)

GUPY_SEARCH_URL = "https://portal.gupy.io/job-search/term={term}"


def _work_model_to_gupy_param(work_model: WorkModel | None) -> str | None:
    if work_model == WorkModel.REMOTE:
        return "remote"
    if work_model == WorkModel.HYBRID:
        return "hybrid"
    if work_model == WorkModel.ONSITE:
        return "on-site"
    return None


def parse_gupy_next_data_from_html(html_text: str) -> dict[str, Any]:
    """Extrai o JSON __NEXT_DATA__ embutido no HTML SSR do portal Gupy."""
    soup = BeautifulSoup(html_text, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if script is None or not script.string:
        raise ValueError("Script __NEXT_DATA__ nao encontrado na resposta da Gupy.")
    return json.loads(script.string)


def parse_gupy_job_items(
    raw_items: list[dict[str, Any]],
    limit: int,
) -> list[CollectedJob]:
    """Converte registros da lista initialJobList.data em CollectedJob."""
    jobs: list[CollectedJob] = []
    for item in raw_items[:limit]:
        title = str(item.get("name") or "").strip()
        if not title:
            continue
        job_id = str(item.get("id") or "").strip()
        company = str(item.get("careerPageName") or "Empresa via Gupy").strip()
        description = clean_html_text(str(item.get("description") or ""))
        if not description:
            description = f"{title} em {company}."

        city = str(item.get("city") or "").strip()
        state = str(item.get("state") or "").strip()
        location = ", ".join(part for part in (city, state) if part) or None

        work_model = map_workplace_type(item.get("workplaceType"))
        if work_model == WorkModel.UNSPECIFIED:
            work_model = infer_work_model(f"{title}\n{location or ''}\n{description}")

        if location is None and work_model == WorkModel.REMOTE:
            location = "Brasil (Remoto)"

        url = str(item.get("jobUrl") or "").strip()
        if not url and job_id:
            url = f"https://portal.gupy.io/job/{job_id}"
        if not url:
            continue

        jobs.append(
            CollectedJob(
                source=JobSource.GUPY,
                external_id=job_id or None,
                title=title,
                company_name=company,
                location=location,
                work_model=work_model,
                seniority=infer_seniority(title, description),
                url=url,
                description_raw=description,
                published_at=parse_utc_datetime(item.get("publishedDate")),
            )
        )
    return jobs


async def collect_gupy_jobs(
    *,
    search_terms: list[str],
    results_per_term: int = 10,
    work_model: WorkModel | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[CollectedJob]:
    """Coleta vagas publicas da Gupy para os termos solicitados."""
    collected: list[CollectedJob] = []
    seen_urls: set[str] = set()
    gupy_workplace = _work_model_to_gupy_param(work_model)
    term_errors: list[Exception] = []

    async with build_httpx_client(transport=transport) as client:
        for term in search_terms:
            encoded_term = quote_plus(term.strip())
            url = GUPY_SEARCH_URL.format(term=encoded_term)
            params: dict[str, str | int] = {"offset": 0}
            if gupy_workplace:
                params["workplaceTypes"] = gupy_workplace

            try:
                response = await client.get(url, params=params)
                response.raise_for_status()

                content_type = response.headers.get("content-type", "").lower()
                if "application/json" in content_type:
                    payload = response.json()
                    raw_items = (
                        ((payload.get("pageProps") or {}).get("initialJobList") or {}).get("data")
                        or []
                    )
                else:
                    next_data = await asyncio.to_thread(
                        parse_gupy_next_data_from_html, response.text
                    )
                    raw_items = (
                        ((next_data.get("props") or {}).get("pageProps") or {})
                        .get("initialJobList", {})
                        .get("data")
                        or []
                    )

                parsed_jobs = await asyncio.to_thread(
                    parse_gupy_job_items, raw_items, results_per_term
                )
            except (httpx.HTTPError, ValueError) as exc:
                term_errors.append(exc)
                continue

            for job in parsed_jobs:
                if job.url not in seen_urls:
                    seen_urls.add(job.url)
                    collected.append(job)

    if not collected and term_errors:
        raise term_errors[0]

    return collected
