"""Testes de integracao da API REST /api/v1/jobs e comparacao multi-perfil."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from httpx import AsyncClient

from app.core import scheduler
from app.models.base import utc_now
from app.models.enums import JobSource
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
