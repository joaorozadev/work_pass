"""Testes do motor de adaptacao anti-alucinacao ancorado no MasterProfile."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.enums import ApplicationStatus, JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.schemas.tailored_resume import TailorGenerateRequest
from app.services.ats_scorer import extract_job_keywords
from app.services.collectors.deduplicator import compute_dedup_hash
from app.services.llm_router import reset_llm_telemetry
from app.services.tailor_service import generate_tailored_resume


@pytest.mark.asyncio
async def test_tailor_blocks_hallucinated_companies_skills_and_metrics(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_llm_telemetry()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-4-hydrogen")
    monkeypatch.setattr(settings, "llm_priority_order", "provider_first")
    monkeypatch.setattr(settings, "resumes_output_dir", str(tmp_path))

    profile = MasterProfile(
        profile_name="Backend",
        target_role="Desenvolvedor Backend Python Senior",
        is_default=True,
        full_name="Joao Silva",
        email="joao@example.com",
        phone="+55 11 99999-1111",
        location="Sao Paulo, SP",
        base_summary="Engenheiro Backend Python com FastAPI e PostgreSQL.",
        experiences=[
            {
                "company": "Empresa Real LTDA",
                "role": "Desenvolvedor Backend",
                "start_date": "2022-01",
                "end_date": None,
                "is_current": True,
                "location": "Remoto",
                "technologies": ["Python", "FastAPI", "PostgreSQL"],
                "bullets": [
                    "Desenvolveu APIs assincronas em FastAPI reduzindo latencia em 35%.",
                    "Estruturou consultas SQL no PostgreSQL.",
                ],
            }
        ],
        education=[
            {
                "institution": "USP",
                "degree": "Bacharelado",
                "field": "Ciencia da Computacao",
                "start_date": "2017",
                "end_date": "2021",
            }
        ],
        skills={
            "languages": ["Python", "SQL"],
            "frameworks": ["FastAPI"],
            "databases": ["PostgreSQL"],
            "devops": ["Docker"],
        },
        projects=[],
        certifications=[],
    )
    db_session.add(profile)

    desc = (
        "Buscamos dev backend Python, FastAPI, PostgreSQL e Docker. "
        "Requisitos obrigatorios incluem Kafka e Kubernetes."
    )
    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Banco XPTO", title="Backend Python Senior"),
        source=JobSource.GUPY,
        title="Backend Python Senior",
        company_name="Banco XPTO",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        seniority="Senior",
        url="https://xpto.gupy.io/jobs/123",
        description_raw=desc,
        extracted_keywords=extract_job_keywords("Backend Python Senior", desc),
        ats_score=65,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    # Simula LLM tentando alucinar Kafka, Kubernetes, empresa falsa e metrica 99%
    hallucinated_llm_output = {
        "headline": "Arquiteto Kafka & Kubernetes Senior",
        "summary": (
            "Engenheiro Backend com experiencia comprovada em Python, FastAPI e PostgreSQL. "
            "Liderou clusters Kubernetes e Kafka aumentando vendas em 99%."
        ),
        "selected_experiences": [
            {
                "source_index": 0,
                "company": "Empresa Alterada Pelo Modelo",
                "role": "CTO",
                "technologies": ["Python", "FastAPI", "Kafka"],
                "bullets": [
                    (
                        "Arquitetou APIs em FastAPI mantendo latencia reduzida em 35% "
                        "com Python e PostgreSQL."
                    ),
                    "Operou mensageria em Kafka em alta escala.",
                    "Aumentou receita em 99% em 2 meses.",
                ],
            },
            {
                "source_index": 99,
                "company": "Google Inventado",
                "role": "Staff Engineer",
                "technologies": ["Kubernetes"],
                "bullets": ["Trabalhou no Google."],
            },
        ],
        "highlighted_skills": ["Python", "FastAPI", "Kafka", "Kubernetes", "Docker"],
        "recruiter_pitch": (
            "Ola! Tenho solida experiencia em Python, FastAPI e PostgreSQL "
            "para contribuir no Banco XPTO. Tambem dominei Kafka e Kubernetes com ganho de 99%."
        ),
        "why_company_answer": (
            "Admiro os desafios de escala em APIs financeiras do Banco XPTO. "
            "Posso aplicar Kubernetes em producao reduzindo custos em 99%."
        ),
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": json.dumps(hallucinated_llm_output)}]}}
                ]
            },
        )

    result = await generate_tailored_resume(
        db_session,
        TailorGenerateRequest(job_posting_id=job.id, master_profile_id=profile.id),
        llm_transport=httpx.MockTransport(handler),
    )

    assert result.llm_provider_used == "gemini-4-hydrogen"
    assert result.application_id is not None
    assert len(result.tailored_content.experiences) == 1

    # Empresa, cargo e data bloqueados ao canonico do Perfil Mestre
    exp0 = result.tailored_content.experiences[0]
    assert exp0.company == "Empresa Real LTDA"
    assert exp0.role == "Desenvolvedor Backend"
    assert "Kafka" not in exp0.technologies
    assert all("Kafka" not in b and "99%" not in b for b in exp0.bullets)

    # Skills e resumo higienizados
    assert "Kafka" not in result.tailored_content.highlighted_skills
    assert "Kubernetes" not in result.tailored_content.highlighted_skills
    assert "Kafka" not in result.tailored_content.summary
    assert "99%" not in result.tailored_content.summary
    assert "Kafka" not in (result.recruiter_pitch or "")
    assert "99%" not in (result.recruiter_pitch or "")
    assert "Banco XPTO" in (result.recruiter_pitch or "")
    assert "Kubernetes" not in (result.why_company_answer or "")
    assert "99%" not in (result.why_company_answer or "")
    assert "Banco XPTO" in (result.why_company_answer or "")
    assert "Kafka" in result.missing_skills_after
    assert len(result.tailored_content.anti_hallucination_warnings) >= 3

    # Arquivos PDF e DOCX gerados com seguranca
    assert result.pdf_path and Path(result.pdf_path).exists()
    assert result.docx_path and Path(result.docx_path).exists()

    # Aplicacao auto-criada no funil em status TAILORING
    from app.models.application import Application

    app_row = await db_session.get(Application, result.application_id)
    assert app_row is not None
    assert app_row.status == ApplicationStatus.TAILORING
