"""Testes deterministicos para coletores Brasil, extrator universal e orquestrador."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pandas as pd
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.schemas.job_posting import JobCollectRequest, JobManualCaptureRequest
from app.services.collectors import jobspy_collector, orchestrator
from app.services.collectors.br_portals_collector import (
    collect_inhire_jobs,
    collect_programathor_jobs,
    collect_vagas_com_jobs,
)
from app.services.collectors.gupy_collector import collect_gupy_jobs
from app.services.collectors.url_extractor import capture_manual_job


def _sample_gupy_html() -> str:
    payload = {
        "props": {
            "pageProps": {
                "initialJobList": {
                    "data": [
                        {
                            "id": 9001,
                            "name": "Pessoa Desenvolvedora Backend Python Senior",
                            "description": (
                                "<p>Requisitos: Python, FastAPI, PostgreSQL, Docker e AWS.</p>"
                                "<p>Diferenciais: Kafka.</p>"
                            ),
                            "careerPageName": "Nubank",
                            "publishedDate": "2026-11-10T12:00:00.000Z",
                            "workplaceType": "remote",
                            "city": "Sao Paulo",
                            "state": "SP",
                            "jobUrl": "https://nubank.gupy.io/jobs/9001",
                        }
                    ],
                    "pagination": {"total": 1, "limit": 10, "offset": 0},
                }
            }
        }
    }
    serialized = json.dumps(payload)
    return (
        f'<html><body><script id="__NEXT_DATA__" type="application/json">'
        f"{serialized}</script></body></html>"
    )


def _mock_br_portals_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        host = request.url.host.lower()

        if host == "portal.gupy.io":
            return httpx.Response(
                200, text=_sample_gupy_html(), headers={"content-type": "text/html"}
            )

        if host == "programathor.com.br":
            if "/jobs/" in request.url.path:
                detail_html = (
                    '<div class="line-height-2-4">'
                    "Buscamos dev Python com FastAPI, PostgreSQL e Docker."
                    "</div>"
                )
                return httpx.Response(200, text=detail_html)
            list_html = (
                '<div class="cell-list">'
                '<a href="/jobs/4242"><h3>Desenvolvedor Python Pleno</h3></a>'
                "<span>Stone Tech</span><span>Remoto</span>"
                "</div>"
            )
            return httpx.Response(200, text=list_html)

        if host == "www.vagas.com.br":
            if "/vagas/" in request.url.path:
                detail_html = (
                    '<div class="job-description__text">'
                    "Engenharia de Dados com Python, PySpark, Airflow e BigQuery."
                    "</div>"
                )
                return httpx.Response(200, text=detail_html)
            list_html = (
                '<li class="vaga">'
                '<a class="link-detalhes-vaga" href="/vagas/v8888/engenheiro-dados">'
                "Engenheiro de Dados Senior</a>"
                '<span class="emprVaga">Itau Unibanco</span>'
                '<span class="vaga-local">Sao Paulo - SP (Hibrido)</span>'
                "</li>"
            )
            return httpx.Response(200, text=list_html)

        if host == "api.inhire.app":
            tenant = request.headers.get("X-Tenant", "")
            if tenant == "olist":
                if request.url.path.endswith("/pages"):
                    return httpx.Response(
                        200,
                        json={
                            "jobsPage": [
                                {
                                    "jobId": "job-olist-1",
                                    "careerPageId": "cp-1",
                                    "displayName": "Backend Python Developer",
                                    "workplaceType": "REMOTE",
                                    "location": "Curitiba, PR",
                                }
                            ]
                        },
                    )
                return httpx.Response(
                    200,
                    json={
                        "jobId": "job-olist-1",
                        "careerPageId": "cp-1",
                        "tenantName": "Olist",
                        "displayName": "Backend Python Developer",
                        "workplaceType": "REMOTE",
                        "location": "Curitiba, PR",
                        "description": "<p>Python, FastAPI, PostgreSQL e Redis.</p>",
                        "publishedAt": "2026-11-11T10:00:00Z",
                    },
                )
            return httpx.Response(404, json={"error": "not found"})

        if host == "empresa.exemplo.com.br" and "vaga-ld" in url:
            ld = {
                "@context": "https://schema.org/",
                "@type": "JobPosting",
                "title": "Engenheiro de Dados Pleno",
                "hiringOrganization": {"@type": "Organization", "name": "Cora"},
                "description": "<p>ETL/ELT com Python, SQL, dbt, Airflow e AWS.</p>",
                "jobLocationType": "TELECOMMUTE",
                "datePosted": "2026-11-12",
            }
            html_doc = (
                "<html><head>"
                f'<script type="application/ld+json">{json.dumps(ld)}</script>'
                "</head><body><h1>Engenheiro de Dados</h1></body></html>"
            )
            return httpx.Response(200, text=html_doc)

        if host == "bloqueado.exemplo.com.br":
            return httpx.Response(403, text="Forbidden")

        return httpx.Response(404, text="Not found")

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_gupy_programathor_vagas_inhire_collectors_parse_cleanly() -> None:
    transport = _mock_br_portals_transport()

    gupy_jobs = await collect_gupy_jobs(search_terms=["Python"], transport=transport)
    assert len(gupy_jobs) == 1
    assert gupy_jobs[0].source == JobSource.GUPY
    assert gupy_jobs[0].company_name == "Nubank"
    assert gupy_jobs[0].work_model == WorkModel.REMOTE
    assert "FastAPI" in gupy_jobs[0].description_raw

    prog_jobs = await collect_programathor_jobs(search_terms=["Python"], transport=transport)
    assert len(prog_jobs) == 1
    assert prog_jobs[0].source == JobSource.PROGRAMATHOR
    assert prog_jobs[0].external_id == "4242"
    assert prog_jobs[0].work_model == WorkModel.REMOTE

    vagas_jobs = await collect_vagas_com_jobs(search_terms=["Dados"], transport=transport)
    assert len(vagas_jobs) == 1
    assert vagas_jobs[0].source == JobSource.VAGAS_COM
    assert vagas_jobs[0].work_model == WorkModel.HYBRID
    assert "PySpark" in vagas_jobs[0].description_raw

    inhire_jobs = await collect_inhire_jobs(
        search_terms=["Python"],
        tenants=["olist", "tenant-invalido"],
        transport=transport,
    )
    assert len(inhire_jobs) == 1
    assert inhire_jobs[0].source == JobSource.INHIRE
    assert inhire_jobs[0].company_name == "Olist"


@pytest.mark.asyncio
async def test_jobspy_wrapper_normalizes_brazil_and_nan_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_calls: list[dict[str, Any]] = []

    def fake_scrape_jobs(**kwargs: Any) -> pd.DataFrame:
        captured_calls.append(kwargs)
        return pd.DataFrame(
            [
                {
                    "id": "li-999",
                    "site": "linkedin",
                    "job_url": "https://www.linkedin.com/jobs/view/999",
                    "title": "Desenvolvedor Backend Python Pleno",
                    "company": "Mercado Livre",
                    "location": "Osasco, SP",
                    "is_remote": False,
                    "description": "Python, FastAPI, Docker e PostgreSQL.",
                    "min_amount": 10000.0,
                    "max_amount": 14000.0,
                    "currency": "BRL",
                    "interval": "monthly",
                    "date_posted": "2026-11-09",
                },
                {
                    "id": float("nan"),
                    "site": "linkedin",
                    "job_url": "https://www.linkedin.com/jobs/view/1000",
                    "title": "DevOps Pleno",
                    "company": float("nan"),
                    "location": float("nan"),
                    "is_remote": True,
                    "description": float("nan"),
                    "min_amount": float("nan"),
                    "max_amount": float("nan"),
                    "currency": float("nan"),
                    "interval": float("nan"),
                    "date_posted": float("nan"),
                },
            ]
        )

    monkeypatch.setattr(jobspy_collector, "scrape_jobs", fake_scrape_jobs)
    jobs = await jobspy_collector.collect_jobspy_source(
        source=JobSource.LINKEDIN,
        search_terms=["Python Backend"],
        location="Brasil",
        results_per_term=5,
    )

    assert len(captured_calls) == 1
    assert captured_calls[0]["location"] == "Brazil"
    assert captured_calls[0]["country_indeed"] == "Brazil"
    assert captured_calls[0]["fetch_description"] is True
    assert len(jobs) == 2
    assert jobs[0].salary_range == "BRL 10,000 - 14,000 (monthly)"
    assert jobs[1].company_name == "Empresa Confidencial"
    assert jobs[1].work_model == WorkModel.REMOTE


@pytest.mark.asyncio
async def test_manual_url_and_raw_text_capture() -> None:
    transport = _mock_br_portals_transport()

    from_ld = await capture_manual_job(
        JobManualCaptureRequest(url="https://empresa.exemplo.com.br/vaga-ld?utm_source=x"),
        transport=transport,
    )
    assert from_ld.title == "Engenheiro de Dados Pleno"
    assert from_ld.company_name == "Cora"
    assert from_ld.work_model == WorkModel.REMOTE
    assert from_ld.url == "https://empresa.exemplo.com.br/vaga-ld"

    from_inhire = await capture_manual_job(
        JobManualCaptureRequest(url="https://olist.inhire.app/vagas/job-olist-1"),
        transport=transport,
    )
    assert from_inhire.source == JobSource.INHIRE
    assert from_inhire.company_name == "Olist"

    with pytest.raises(HTTPException) as exc_info:
        await capture_manual_job(
            JobManualCaptureRequest(url="https://bloqueado.exemplo.com.br/vaga"),
            transport=transport,
        )
    assert exc_info.value.status_code == 422

    from_text = await capture_manual_job(
        JobManualCaptureRequest(
            raw_text=(
                "Cargo: Desenvolvedor Python Pleno\n"
                "Empresa: Stone\n"
                "Local: Remoto\n"
                "Requisitos: Python, FastAPI, PostgreSQL e Docker."
            )
        )
    )
    assert from_text.source == JobSource.MANUAL_URL
    assert from_text.title == "Desenvolvedor Python Pleno"
    assert from_text.company_name == "Stone"
    assert from_text.work_model == WorkModel.REMOTE


@pytest.mark.asyncio
async def test_orchestrator_isolates_failures_deduplicates_and_persists(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile = MasterProfile(
        profile_name="Backend",
        target_role="Desenvolvedor Backend Python Senior",
        is_default=True,
        full_name="Joao",
        email="joao@example.com",
        phone="11999999999",
        location="Sao Paulo",
        base_summary="Desenvolvedor Python com FastAPI, PostgreSQL e Docker.",
        experiences=[
            {
                "company": "Fin",
                "role": "Backend Python Senior",
                "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                "bullets": ["Desenvolveu APIs reduzindo latencia em 30%."],
            }
        ],
        skills={"languages": ["Python", "SQL"], "frameworks": ["FastAPI", "Docker"]},
        projects=[],
        certifications=[],
    )
    db_session.add(profile)
    await db_session.commit()

    # Injeta LinkedIn falhando e Indeed retornando duplicata exata da vaga Gupy (Nubank)
    def fake_scrape_jobs(**kwargs: Any) -> pd.DataFrame:
        site = kwargs["site_name"][0]
        if site == "linkedin":
            raise RuntimeError("Rate limit simulado LinkedIn")
        return pd.DataFrame(
            [
                {
                    "id": "ind-1",
                    "site": "indeed",
                    "job_url": "https://br.indeed.com/viewjob?jk=123",
                    "title": "Pessoa Desenvolvedora Backend Python Senior (Remoto)",
                    "company": "Nubank S.A.",
                    "location": "Brasil",
                    "is_remote": True,
                    "description": "Python, FastAPI e PostgreSQL.",
                }
            ]
        )

    monkeypatch.setattr(jobspy_collector, "scrape_jobs", fake_scrape_jobs)
    transport = _mock_br_portals_transport()

    req = JobCollectRequest(
        search_terms=["Python"],
        sources=[JobSource.GUPY, JobSource.LINKEDIN, JobSource.INDEED, JobSource.INHIRE],
        results_per_source=5,
    )
    report1 = await orchestrator.collect_and_persist_jobs(
        session=db_session, request=req, http_transport=transport
    )

    by_source = {item.source: item for item in report1.sources}
    assert by_source[JobSource.LINKEDIN].error is not None
    assert (
        report1.total_inserted == 2
    )  # Nubank (Gupy) + Olist (InHire); Indeed era duplicata da Gupy
    assert report1.total_duplicates_skipped == 1

    rows = (await db_session.execute(select(JobPosting))).scalars().all()
    assert len(rows) == 2
    assert all(row.ats_score > 0 for row in rows)

    # Segunda execucao nao insere duplicatas
    report2 = await orchestrator.collect_and_persist_jobs(
        session=db_session, request=req, http_transport=transport
    )
    assert report2.total_inserted == 0
    assert report2.total_duplicates_skipped >= 2


@pytest.mark.asyncio
async def test_url_extractor_blocks_ssrf_and_redirects_to_private_ips() -> None:
    def redirect_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "publica.exemplo.com.br":
            return httpx.Response(
                302,
                headers={"Location": "http://127.0.0.1:8000/internal-admin"},
            )
        return httpx.Response(200, text="should never be reached")

    transport = httpx.MockTransport(redirect_handler)
    for bad_url in (
        "file:///etc/passwd",
        "http://127.0.0.1:5435/",
        "http://169.254.169.254/latest/meta-data/",
        "http://localhost:8000/health",
        "https://publica.exemplo.com.br/vaga-redirect",
    ):
        with pytest.raises(HTTPException) as exc_info:
            await capture_manual_job(JobManualCaptureRequest(url=bad_url), transport=transport)
        assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_collectors_isolate_partial_term_failures_and_programathor_location() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host.lower()
        url_str = str(request.url)

        if host == "portal.gupy.io":
            if "term=erro" in url_str:
                return httpx.Response(500, text="Gupy instavel")
            if "term=nulo" in url_str:
                payload = {
                    "props": {
                        "pageProps": {
                            "initialJobList": {"data": None},
                        }
                    }
                }
                return httpx.Response(
                    200,
                    text=(
                        '<script id="__NEXT_DATA__" type="application/json">'
                        f"{json.dumps(payload)}</script>"
                    ),
                )
            return httpx.Response(200, text=_sample_gupy_html())

        if host == "programathor.com.br":
            if "erro" in request.url.path:
                return httpx.Response(503, text="Indisponivel")
            if "/jobs/" in request.url.path:
                return httpx.Response(
                    200,
                    text='<div class="line-height-2-4">Java Spring Boot e PostgreSQL.</div>',
                )
            # Span "Spring Boot" contem "sp" mas nao deve virar location
            return httpx.Response(
                200,
                text=(
                    '<div class="cell-list">'
                    '<a href="/jobs/7777"><h3>Dev Java Pleno</h3></a>'
                    "<span>Acme Tech</span><span>Spring Boot</span>"
                    "</div>"
                ),
            )

        return httpx.Response(404, text="Not found")

    transport = httpx.MockTransport(handler)
    gupy_jobs = await collect_gupy_jobs(
        search_terms=["Python", "nulo", "erro"],
        transport=transport,
    )
    assert len(gupy_jobs) == 1
    assert gupy_jobs[0].company_name == "Nubank"

    prog_jobs = await collect_programathor_jobs(
        search_terms=["Java", "erro"],
        transport=transport,
    )
    assert len(prog_jobs) == 1
    assert prog_jobs[0].location is None
