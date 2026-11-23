"""Testes de integracao da API REST /api/v1/jobs e comparacao multi-perfil."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import scheduler
from app.models.base import utc_now
from app.models.enums import JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.schemas.job_posting import JobCollectReport, SourceCollectSummary
from app.services.collectors import orchestrator


def _backend_profile_payload() -> dict[str, Any]:
    return {
        "profile_name": "Backend",
        "target_role": "Desenvolvedor Backend Python Senior",
        "is_default": True,
        "full_name": "Joao Silva",
        "email": "joao@example.com",
        "phone": "+55 11 99999-1111",
        "location": "Sao Paulo, SP",
        "base_summary": (
            "Engenheiro Backend especializado em APIs REST de alta disponibilidade "
            "com Python, FastAPI, PostgreSQL, Docker e AWS."
        ),
        "experiences": [
            {
                "company": "Fintech Alfa",
                "role": "Desenvolvedor Backend Senior",
                "start_date": "2022-01",
                "end_date": None,
                "is_current": True,
                "location": "Remoto",
                "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "AWS"],
                "bullets": [
                    "Arquitetou APIs REST em FastAPI reduzindo latencia em 35%.",
                    "Implementou testes automatizados com Pytest.",
                ],
            }
        ],
        "education": [],
        "skills": {
            "languages": ["Python", "SQL"],
            "frameworks": ["FastAPI", "SQLAlchemy", "Pytest"],
            "databases": ["PostgreSQL", "Redis"],
            "devops": ["Docker", "AWS"],
        },
        "projects": [],
        "certifications": [],
    }


def _data_profile_payload() -> dict[str, Any]:
    return {
        "profile_name": "Dados",
        "target_role": "Engenheiro de Dados Pleno",
        "is_default": False,
        "full_name": "Joao Silva",
        "email": "joao@example.com",
        "phone": "+55 11 99999-1111",
        "location": "Sao Paulo, SP",
        "base_summary": (
            "Engenheiro de Dados com foco em pipelines ETL/ELT, Data Warehouse, "
            "analytics e governanca em nuvem com PySpark, Airflow, dbt e BigQuery."
        ),
        "experiences": [
            {
                "company": "Data Beta",
                "role": "Engenheiro de Dados Pleno",
                "start_date": "2023-01",
                "end_date": None,
                "is_current": True,
                "location": "Remoto",
                "technologies": ["Python", "PySpark", "Apache Airflow", "dbt", "BigQuery"],
                "bullets": [
                    "Construiu pipelines ETL diarios processando 200GB com PySpark e dbt.",
                    "Reduziu custos de consultas SQL no BigQuery em 40%.",
                ],
            }
        ],
        "education": [],
        "skills": {
            "languages": ["Python", "SQL"],
            "frameworks": ["PySpark", "Apache Airflow", "dbt", "Pandas"],
            "databases": ["BigQuery", "PostgreSQL"],
            "devops": ["Docker", "GCP"],
        },
        "projects": [],
        "certifications": [],
    }


@pytest.mark.asyncio
async def test_jobs_capture_filter_multiprofile_hide_save_and_rescore(
    api_client: AsyncClient,
) -> None:
    res_be = await api_client.post("/api/v1/master-profiles", json=_backend_profile_payload())
    assert res_be.status_code == 201
    be_id = res_be.json()["id"]

    res_da = await api_client.post("/api/v1/master-profiles", json=_data_profile_payload())
    assert res_da.status_code == 201
    da_id = res_da.json()["id"]

    # Captura 1 vaga Backend (Remoto) e 1 vaga Dados (Hibrido)
    cap_be = await api_client.post(
        "/api/v1/jobs/capture",
        json={
            "title": "Desenvolvedor Backend Python Senior",
            "company_name": "Pagamentos X",
            "work_model": "REMOTE",
            "raw_text": (
                "Vaga 100% remota para APIs REST de pagamentos com Python, "
                "FastAPI, PostgreSQL, Docker e AWS."
            ),
        },
    )
    assert cap_be.status_code == 201
    be_job = cap_be.json()

    cap_da = await api_client.post(
        "/api/v1/jobs/capture",
        json={
            "title": "Engenheiro de Dados Pleno",
            "company_name": "Analytics Y",
            "work_model": "HYBRID",
            "raw_text": (
                "Modelo hibrido. Pipelines ETL/ELT e Data Warehouse usando "
                "Python, SQL, PySpark, Apache Airflow, dbt e BigQuery."
            ),
        },
    )
    assert cap_da.status_code == 201
    da_job = cap_da.json()

    assert be_job["ats_score"] > da_job["ats_score"]

    # Comparacao dinamica no perfil Dados deve inverter a lideranca sem alterar DB
    list_da = await api_client.get(f"/api/v1/jobs?profile_id={da_id}")
    assert list_da.status_code == 200
    body_da = list_da.json()
    assert body_da["total"] == 2
    assert body_da["evaluated_profile_name"] == "Dados"
    assert body_da["items"][0]["id"] == da_job["id"]
    assert body_da["items"][0]["ats_score"] > body_da["items"][1]["ats_score"]

    # Filtros combinados (Remoto + busca textual)
    filtered = await api_client.get("/api/v1/jobs?work_model=REMOTE&search=Pagamentos")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == be_job["id"]

    # Ocultar e restaurar vaga
    hide_resp = await api_client.patch(
        f"/api/v1/jobs/{da_job['id']}",
        json={"is_hidden": True},
    )
    assert hide_resp.status_code == 200
    assert hide_resp.json()["is_hidden"] is True

    visible_only = await api_client.get("/api/v1/jobs")
    assert visible_only.json()["total"] == 1
    with_hidden = await api_client.get("/api/v1/jobs?include_hidden=true")
    assert with_hidden.json()["total"] == 2

    await api_client.patch(f"/api/v1/jobs/{da_job['id']}", json={"is_hidden": False})

    # Salvar vaga no Kanban (idempotente)
    save1 = await api_client.post(f"/api/v1/jobs/{be_job['id']}/save-application")
    assert save1.status_code == 200
    save1_body = save1.json()
    assert save1_body["already_existed"] is False
    assert save1_body["status"] == "SAVED"

    save2 = await api_client.post(f"/api/v1/jobs/{be_job['id']}/save-application")
    assert save2.status_code == 200
    assert save2.json()["already_existed"] is True
    assert save2.json()["application_id"] == save1_body["application_id"]

    detail_be = await api_client.get(f"/api/v1/jobs/{be_job['id']}")
    assert detail_be.status_code == 200
    assert detail_be.json()["is_saved_application"] is True
    assert detail_be.json()["application_id"] == save1_body["application_id"]

    # Recalcular scores persistidos para o perfil Dados
    rescore = await api_client.post("/api/v1/jobs/rescore", json={"profile_id": da_id})
    assert rescore.status_code == 200
    assert rescore.json()["updated_count"] == 2
    assert rescore.json()["profile_id"] == da_id

    list_persisted = await api_client.get("/api/v1/jobs")
    assert list_persisted.json()["items"][0]["id"] == da_job["id"]

    # Recalcular de volta para Backend
    rescore_be = await api_client.post("/api/v1/jobs/rescore", json={"profile_id": be_id})
    assert rescore_be.status_code == 200
    assert (await api_client.get("/api/v1/jobs")).json()["items"][0]["id"] == be_job["id"]

    # 404 para UUID inexistente
    not_found = await api_client.get(f"/api/v1/jobs/{uuid.uuid4()}")
    assert not_found.status_code == 404


@pytest.mark.asyncio
async def test_collector_status_and_trigger_endpoint(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = utc_now()
    fake_report = JobCollectReport(
        started_at=now,
        finished_at=now,
        total_fetched=3,
        total_inserted=2,
        total_duplicates_skipped=1,
        sources=[
            SourceCollectSummary(source=JobSource.GUPY, fetched=3, inserted=2, duplicates_skipped=1)
        ],
    )

    async def fake_collect(**kwargs: Any) -> JobCollectReport:
        return fake_report

    monkeypatch.setattr(scheduler, "collect_and_persist_jobs", fake_collect)
    monkeypatch.setattr(orchestrator, "collect_and_persist_jobs", fake_collect)

    status_before = await api_client.get("/api/v1/jobs/collector-status")
    assert status_before.status_code == 200
    assert status_before.json()["scheduler_enabled"] is False

    collect_resp = await api_client.post(
        "/api/v1/jobs/collect",
        json={"search_terms": ["Python Backend"], "sources": ["GUPY"], "results_per_source": 5},
    )
    assert collect_resp.status_code == 200
    assert collect_resp.json()["total_inserted"] == 2

    status_after = await api_client.get("/api/v1/jobs/collector-status")
    assert status_after.status_code == 200
    assert status_after.json()["last_report"]["total_inserted"] == 2


@pytest.mark.asyncio
async def test_jobs_advanced_filters_state_period_salary_kanban_and_sorting(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    prof_resp = await api_client.post("/api/v1/master-profiles", json=_backend_profile_payload())
    assert prof_resp.status_code == 201
    profile_id = prof_resp.json()["id"]

    now = utc_now()
    job_sp = JobPosting(
        dedup_hash="hash-sp-spring-salary",
        source=JobSource.GUPY,
        title="Backend Python FastAPI",
        company_name="Zeta Tech",
        location="Campinas - SP",
        work_model=WorkModel.HYBRID,
        salary_range="R$ 12.000 - R$ 15.000",
        url="https://example.com/vagas/sp-1",
        description_raw="Python FastAPI PostgreSQL Docker AWS",
        extracted_keywords={"hard_skills": ["Python", "FastAPI"], "required_skills": ["Python"]},
        ats_score=88,
        scraped_at=now - timedelta(days=1),
        published_at=now - timedelta(days=1),
    )
    job_spring_ba = JobPosting(
        dedup_hash="hash-ba-vitoria-conquista",
        source=JobSource.LINKEDIN,
        title="Engenheiro Spring Boot Java",
        company_name="Alfa Bank",
        location="Vitória da Conquista - BA",
        work_model=WorkModel.ONSITE,
        salary_range=None,
        url="https://example.com/vagas/ba-1",
        description_raw="Spring Boot microservices em Java",
        extracted_keywords={"hard_skills": ["Java"], "required_skills": ["Java"]},
        ats_score=45,
        scraped_at=now - timedelta(days=2),
        published_at=now - timedelta(days=2),
    )
    job_es_old = JobPosting(
        dedup_hash="hash-es-old",
        source=JobSource.INHIRE,
        title="Desenvolvedor Python",
        company_name="Beta Cloud",
        location="Vitória - ES",
        work_model=WorkModel.REMOTE,
        salary_range="R$ 10.000",
        url="https://example.com/vagas/es-1",
        description_raw="Python Docker SQL",
        extracted_keywords={"hard_skills": ["Python"], "required_skills": ["Python"]},
        ats_score=72,
        scraped_at=now - timedelta(days=20),
        published_at=now - timedelta(days=20),
    )
    db_session.add_all([job_sp, job_spring_ba, job_es_old])
    await db_session.commit()

    # Salva apenas job_sp no Kanban
    save_resp = await api_client.post(f"/api/v1/jobs/{job_sp.id}/save-application")
    assert save_resp.status_code == 200

    # Filtro por estado SP: deve trazer Campinas - SP e nunca 'Spring Boot' / BA
    sp_resp = await api_client.get("/api/v1/jobs?state=sp")
    assert sp_resp.status_code == 200
    assert [item["id"] for item in sp_resp.json()["items"]] == [str(job_sp.id)]

    # Filtro por estado ES: deve trazer Vitória - ES e nunca Vitória da Conquista - BA
    es_resp = await api_client.get("/api/v1/jobs?state=ES")
    assert es_resp.status_code == 200
    assert [item["id"] for item in es_resp.json()["items"]] == [str(job_es_old.id)]

    # Filtro por estado BA: encontra por extenso / polo sem colidir com ES
    ba_resp = await api_client.get("/api/v1/jobs?state=BA")
    assert ba_resp.status_code == 200
    assert [item["id"] for item in ba_resp.json()["items"]] == [str(job_spring_ba.id)]

    # UF invalida retorna 422
    bad_state = await api_client.get("/api/v1/jobs?state=XX")
    assert bad_state.status_code == 422

    # Filtro por periodo (ultimos 7 dias exclui vaga de 20 dias)
    recent_resp = await api_client.get("/api/v1/jobs?posted_days=7")
    assert recent_resp.status_code == 200
    assert recent_resp.json()["total"] == 2

    # Filtro por faixa salarial
    salary_resp = await api_client.get("/api/v1/jobs?has_salary=true")
    assert salary_resp.status_code == 200
    assert {item["id"] for item in salary_resp.json()["items"]} == {
        str(job_sp.id),
        str(job_es_old.id),
    }

    # Nao gera falso positivo de 'to' (TO) ou 'Serra' (ES)
    no_to_fp = await api_client.get("/api/v1/jobs?state=TO")
    assert no_to_fp.status_code == 200
    assert no_to_fp.json()["total"] == 0

    # Filtro status no Kanban (saved vs unsaved)
    saved_resp = await api_client.get("/api/v1/jobs?saved_status=saved")
    assert saved_resp.status_code == 200
    assert [item["id"] for item in saved_resp.json()["items"]] == [str(job_sp.id)]

    unsaved_resp = await api_client.get("/api/v1/jobs?saved_status=unsaved")
    assert unsaved_resp.status_code == 200
    assert {item["id"] for item in unsaved_resp.json()["items"]} == {
        str(job_spring_ba.id),
        str(job_es_old.id),
    }

    # Ordenacao por empresa (A-Z) no modo SQL e no modo multi-perfil
    by_company = await api_client.get("/api/v1/jobs?sort_by=company_asc")
    assert by_company.status_code == 200
    assert [item["company_name"] for item in by_company.json()["items"]] == [
        "Alfa Bank",
        "Beta Cloud",
        "Zeta Tech",
    ]

    by_recent_profile = await api_client.get(
        f"/api/v1/jobs?profile_id={profile_id}&sort_by=recent_desc"
    )
    assert by_recent_profile.status_code == 200
    assert [item["id"] for item in by_recent_profile.json()["items"]] == [
        str(job_sp.id),
        str(job_spring_ba.id),
        str(job_es_old.id),
    ]
