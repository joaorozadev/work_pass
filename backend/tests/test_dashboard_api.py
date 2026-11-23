"""Testes de integracao da API de Visao Geral (/api/v1/dashboard/summary)."""

from __future__ import annotations

from datetime import timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.base import utc_now
from app.models.enums import JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.schemas.tailored_resume import LLMProvidersStatusResponse, LLMProviderStatusItem
from app.services.ats_scorer import extract_job_keywords
from app.services.collectors.deduplicator import compute_dedup_hash
from app.services.llm_router import LLMResult


def _build_providers_status(
    *,
    gemini_configured: bool,
    groq_configured: bool = False,
    ollama_reachable: bool = False,
) -> LLMProvidersStatusResponse:
    return LLMProvidersStatusResponse(
        fallback_order=["Gemini Free Tier", "Groq Free Tier", "Ollama Local"],
        last_provider_used=None,
        priority_mode="performance",
        execution_queue=["gemini:gemini-4-hydrogen"],
        providers=[
            LLMProviderStatusItem(
                provider="gemini",
                model="gemini-4-hydrogen",
                configured=gemini_configured,
                reachable=None,
            ),
            LLMProviderStatusItem(
                provider="groq",
                model="qwen/qwen3.8-27b",
                configured=groq_configured,
                reachable=None,
            ),
            LLMProviderStatusItem(
                provider="ollama",
                model="llama3.1:8b",
                configured=True,
                reachable=ollama_reachable,
            ),
        ],
    )


@pytest.mark.asyncio
async def test_dashboard_summary_empty_then_progressive_updates(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valida estado inicial zerado e atualizacao completa de onboarding, funil, prazos e vagas."""
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "imap_enabled", False)
    monkeypatch.setattr(settings, "imap_user", "")
    monkeypatch.setattr(settings, "imap_app_password", "")

    providers_flag = {"gemini": False}

    async def fake_providers_status() -> LLMProvidersStatusResponse:
        return _build_providers_status(gemini_configured=providers_flag["gemini"])

    monkeypatch.setattr(
        "app.services.llm_router.get_llm_providers_status",
        fake_providers_status,
    )

    # 1. Estado inicial completamente vazio
    empty_resp = await api_client.get("/api/v1/dashboard/summary")
    assert empty_resp.status_code == 200
    empty_data = empty_resp.json()

    assert empty_data["profiles_count"] == 0
    assert empty_data["active_ai_providers_count"] == 0
    assert empty_data["onboarding"] == {
        "has_master_profile": False,
        "has_ai_provider_configured": False,
        "has_collected_jobs": False,
        "has_tailored_resume": False,
        "has_kanban_application": False,
        "has_imap_configured": False,
        "completed_steps": 0,
        "total_steps": 5,
    }
    assert empty_data["funnel"] == {
        "total_applications": 0,
        "active_applications": 0,
        "interviews_count": 0,
        "offers_count": 0,
        "response_rate_pct": 0.0,
        "upcoming_deadlines_count": 0,
        "overdue_deadlines_count": 0,
    }
    assert empty_data["upcoming_deadlines"] == []
    assert empty_data["top_jobs"] == []

    # 2. Cria Perfil Mestre e configura provedor de IA
    profile_resp = await api_client.post(
        "/api/v1/master-profiles",
        json={
            "profile_name": "João - Backend",
            "target_role": "Desenvolvedor Backend Python",
            "is_default": True,
            "full_name": "João Silva",
            "email": "joao@example.com",
            "phone": "+55 11 98888-7777",
            "location": "São Paulo, SP",
            "base_summary": "Desenvolvedor Backend com Python, FastAPI e PostgreSQL.",
            "experiences": [
                {
                    "company": "FinTech Brasil",
                    "role": "Desenvolvedor Backend",
                    "start_date": "2023-01",
                    "is_current": True,
                    "technologies": ["Python", "FastAPI", "PostgreSQL"],
                    "bullets": ["Construiu APIs assíncronas em FastAPI."],
                }
            ],
            "skills": {
                "languages": ["Python", "SQL"],
                "frameworks": ["FastAPI"],
                "databases": ["PostgreSQL"],
            },
        },
    )
    assert profile_resp.status_code == 201
    profile_id = profile_resp.json()["id"]

    providers_flag["gemini"] = True
    monkeypatch.setattr(settings, "imap_enabled", True)

    # 3. Insere vagas no Radar (1 salva futuramente via estudio, 1 nao salva, 1 oculta)
    desc_high = "Vaga Backend Python com FastAPI e PostgreSQL."
    job_high = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Banco Azul", title="Dev Python Sênior"),
        source=JobSource.GUPY,
        title="Dev Python Sênior",
        company_name="Banco Azul",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        url="https://bancoazul.gupy.io/jobs/1",
        description_raw=desc_high,
        extracted_keywords=extract_job_keywords("Dev Python Sênior", desc_high),
        ats_score=92,
        ats_breakdown={},
        is_hidden=False,
    )
    job_mid = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Loja Verde", title="Analista de Dados"),
        source=JobSource.LINKEDIN,
        title="Analista de Dados",
        company_name="Loja Verde",
        location="São Paulo, SP",
        work_model=WorkModel.HYBRID,
        url="https://linkedin.com/jobs/view/2",
        description_raw="SQL, Power BI e Python.",
        extracted_keywords=extract_job_keywords("Analista de Dados", "SQL, Power BI e Python."),
        ats_score=74,
        ats_breakdown={},
        is_hidden=False,
    )
    job_hidden = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Oculta Corp", title="Staff Engineer"),
        source=JobSource.INDEED,
        title="Staff Engineer",
        company_name="Oculta Corp",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        url="https://indeed.com/viewjob?jk=3",
        description_raw="Python e Arquitetura.",
        ats_score=99,
        ats_breakdown={},
        is_hidden=True,
    )
    db_session.add_all([job_high, job_mid, job_hidden])
    await db_session.commit()

    # 4. Gera curriculo adaptado (auto-cria candidatura TAILORING vinculada a job_high)
    async def fake_generate_structured_json(**_kwargs: object) -> LLMResult:
        return LLMResult(
            provider_used="gemini:gemini-4-hydrogen",
            attempts=[{"provider": "gemini", "status": "sucesso"}],
            payload={
                "headline": "Desenvolvedor Backend Python",
                "summary": "Desenvolvedor Backend com Python, FastAPI e PostgreSQL.",
                "selected_experiences": [
                    {
                        "source_index": 0,
                        "technologies": ["Python", "FastAPI", "PostgreSQL"],
                        "bullets": ["Construiu APIs assíncronas em FastAPI."],
                    }
                ],
                "highlighted_skills": ["Python", "FastAPI", "PostgreSQL"],
                "recruiter_pitch": "Olá! Tenho experiência em Python e FastAPI.",
                "why_company_answer": "Interesse nos desafios do Banco Azul.",
            },
        )

    monkeypatch.setattr(
        "app.services.tailor_service.generate_structured_json",
        fake_generate_structured_json,
    )
    tailor_resp = await api_client.post(
        "/api/v1/tailor/generate",
        json={
            "job_posting_id": str(job_high.id),
            "master_profile_id": profile_id,
        },
    )
    assert tailor_resp.status_code == 201

    # 5. Cria candidaturas no Kanban com prazo atrasado, prazo proximo, proposta e rejeitada
    now = utc_now()
    overdue_dt = now - timedelta(days=1, hours=2)
    upcoming_dt = now + timedelta(days=2)

    overdue_app = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Nubank",
            "role_title": "Engenheiro Backend",
            "platform": "Gupy",
            "status": "INTERVIEW",
            "master_profile_id": profile_id,
            "next_action_date": overdue_dt.isoformat(),
        },
    )
    assert overdue_app.status_code == 201

    upcoming_app = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Stone",
            "role_title": "Dev Python Pleno",
            "platform": "InHire",
            "status": "SCREENING",
            "master_profile_id": profile_id,
            "next_action_date": upcoming_dt.isoformat(),
        },
    )
    assert upcoming_app.status_code == 201

    offer_app = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Cora",
            "role_title": "Backend Sênior",
            "platform": "Direto",
            "status": "OFFER",
            "master_profile_id": profile_id,
        },
    )
    assert offer_app.status_code == 201

    # Candidatura encerrada com prazo passado nao deve entrar nos alertas de prazo nem ativas
    closed_app = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Antiga SA",
            "role_title": "Dev Python",
            "platform": "LinkedIn",
            "status": "REJECTED",
            "master_profile_id": profile_id,
            "next_action_date": (now - timedelta(days=5)).isoformat(),
        },
    )
    assert closed_app.status_code == 201

    # 6. Valida Dashboard consolidado apos todas as acoes
    summary_resp = await api_client.get("/api/v1/dashboard/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()

    assert summary["profiles_count"] == 1
    assert summary["active_ai_providers_count"] == 1
    assert summary["onboarding"] == {
        "has_master_profile": True,
        "has_ai_provider_configured": True,
        "has_collected_jobs": True,
        "has_tailored_resume": True,
        "has_kanban_application": True,
        "has_imap_configured": True,
        "completed_steps": 5,
        "total_steps": 5,
    }

    # Total=5 (1 TAILORING + 1 INTERVIEW + 1 SCREENING + 1 OFFER + 1 REJECTED)
    # Ativas=4; Entrevistas=1; Propostas=1; Avancadas=3 / Enviadas+=4 => 75.0%
    assert summary["funnel"] == {
        "total_applications": 5,
        "active_applications": 4,
        "interviews_count": 1,
        "offers_count": 1,
        "response_rate_pct": 75.0,
        "upcoming_deadlines_count": 1,
        "overdue_deadlines_count": 1,
    }

    deadlines = summary["upcoming_deadlines"]
    assert len(deadlines) == 2
    assert deadlines[0]["company_name"] == "Nubank"
    assert deadlines[0]["is_overdue"] is True
    assert deadlines[0]["master_profile_name"] == "João - Backend"
    assert deadlines[1]["company_name"] == "Stone"
    assert deadlines[1]["is_overdue"] is False
    assert deadlines[1]["master_profile_name"] == "João - Backend"

    top_jobs = summary["top_jobs"]
    assert len(top_jobs) == 2
    assert [j["company_name"] for j in top_jobs] == ["Banco Azul", "Loja Verde"]
    assert top_jobs[0]["is_saved_application"] is True
    assert top_jobs[1]["is_saved_application"] is False
