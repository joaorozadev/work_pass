"""Testes de integracao da API /api/v1/tailor e downloads ATS-Clean."""

from __future__ import annotations

import copy
import io
import uuid
from pathlib import Path

import httpx
import pdfplumber
import pytest
from docx import Document
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.enums import JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.models.tailored_resume import TailoredResume
from app.services.ats_scorer import extract_job_keywords
from app.services.collectors.deduplicator import compute_dedup_hash
from app.services.llm_router import LLMResult, LLMRouterError, reset_llm_telemetry


@pytest.mark.asyncio
async def test_tailor_api_full_flow_edit_and_downloads(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_llm_telemetry()

    profile_resp = await api_client.post(
        "/api/v1/master-profiles",
        json={
            "profile_name": "Backend",
            "target_role": "Desenvolvedor Backend Python",
            "is_default": True,
            "full_name": "João da Conceição",
            "email": "joao@example.com",
            "phone": "+55 11 98888-7777",
            "location": "São Paulo, SP",
            "base_summary": "Desenvolvedor Backend com experiência em Python e SQL.",
            "experiences": [
                {
                    "company": "FinTech Brasil",
                    "role": "Desenvolvedor Backend Pleno",
                    "start_date": "2022-03",
                    "end_date": None,
                    "is_current": True,
                    "location": "Remoto",
                    "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                    "bullets": [
                        "Construiu microsserviços assíncronos em FastAPI e Python.",
                        "Otimizou consultas analíticas em PostgreSQL com ganho de 30%.",
                    ],
                }
            ],
            "education": [
                {
                    "institution": "UNICAMP",
                    "degree": "Bacharelado",
                    "field": "Engenharia de Computação",
                    "start_date": "2018",
                    "end_date": "2021",
                }
            ],
            "skills": {
                "languages": ["Python", "SQL"],
                "frameworks": ["FastAPI"],
                "databases": ["PostgreSQL"],
                "devops": ["Docker"],
            },
            "projects": [],
            "certifications": [],
        },
    )
    assert profile_resp.status_code == 201
    profile_id = profile_resp.json()["id"]

    desc = "Vaga Backend Sênior com Python, FastAPI, PostgreSQL, Docker e Kafka."
    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Mercado Azul", title="Dev Backend Python"),
        source=JobSource.GUPY,
        title="Dev Backend Python",
        company_name="Mercado Azul",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        seniority="Pleno",
        url="https://mercadoazul.gupy.io/jobs/77",
        description_raw=desc,
        extracted_keywords=extract_job_keywords("Dev Backend Python", desc),
        ats_score=80,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    async def fake_generate_structured_json(**_kwargs: object) -> LLMResult:
        return LLMResult(
            provider_used="llama-3.3-70b-versatile",
            attempts=[
                {"provider": "gemini", "status": "falha", "detail": "HTTP 429"},
                {"provider": "groq", "status": "sucesso"},
            ],
            payload={
                "headline": "Desenvolvedor Backend Python | FastAPI & PostgreSQL",
                "summary": (
                    "Desenvolvedor Backend com forte atuação em Python, FastAPI, "
                    "PostgreSQL e Docker para serviços escaláveis."
                ),
                "selected_experiences": [
                    {
                        "source_index": 0,
                        "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                        "bullets": [
                            "Construiu microsserviços assíncronos em FastAPI e Python.",
                            "Otimizou consultas analíticas em PostgreSQL com ganho de 30%.",
                        ],
                    }
                ],
                "highlighted_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kafka"],
                "recruiter_pitch": "Olá! Tenho experiência sólida em Python e FastAPI.",
                "why_company_answer": "Quero contribuir com a plataforma da Mercado Azul.",
            },
        )

    monkeypatch.setattr(
        "app.services.tailor_service.generate_structured_json",
        fake_generate_structured_json,
    )

    gen_resp = await api_client.post(
        "/api/v1/tailor/generate",
        json={
            "job_posting_id": str(job.id),
            "master_profile_id": profile_id,
            "target_language": "pt-BR",
            "tone": "objetivo",
        },
    )
    assert gen_resp.status_code == 201
    created = gen_resp.json()
    resume_id = created["id"]

    assert created["llm_provider_used"] == "llama-3.3-70b-versatile"
    assert "Kafka" in created["missing_skills_after"]
    assert "Kafka" not in created["tailored_content"]["highlighted_skills"]
    assert "João da Conceição" in created["html_preview"]

    list_resp = await api_client.get(f"/api/v1/tailor?job_posting_id={job.id}")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    detail_resp = await api_client.get(f"/api/v1/tailor/{resume_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["id"] == resume_id

    updated_content = dict(created["tailored_content"])
    updated_content["summary"] = (
        "Especialista Python com domínio de FastAPI, PostgreSQL e containers Docker."
    )
    patch_resp = await api_client.patch(
        f"/api/v1/tailor/{resume_id}",
        json={
            "tailored_content": updated_content,
            "recruiter_pitch": "Olá time Mercado Azul, segue meu perfil Python/FastAPI.",
            "why_company_answer": "Acompanho a escala de pagamentos da Mercado Azul.",
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["recruiter_pitch"].startswith("Olá time Mercado Azul")
    assert "Especialista Python" in patched["html_preview"]

    pdf_path = Path(patched["pdf_path"])
    assert pdf_path.exists()
    pdf_path.unlink()

    pdf_resp = await api_client.get(f"/api/v1/tailor/{resume_id}/download/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content.startswith(b"%PDF")
    assert pdf_path.resolve().is_relative_to(settings.resumes_output_path.resolve())

    docx_resp = await api_client.get(f"/api/v1/tailor/{resume_id}/download/docx")
    assert docx_resp.status_code == 200
    assert "wordprocessingml.document" in docx_resp.headers["content-type"]
    doc = Document(io.BytesIO(docx_resp.content))
    assert len(doc.tables) == 0
    assert any("João da Conceição" in p.text for p in doc.paragraphs)


@pytest.mark.asyncio
async def test_tailor_api_providers_status_and_error_handling(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    status_resp = await api_client.get("/api/v1/tailor/providers-status")
    assert status_resp.status_code == 200
    body = status_resp.json()
    assert body["fallback_order"] == ["Gemini Free Tier", "Groq Free Tier", "Ollama Local"]
    assert [p["provider"] for p in body["providers"]] == ["gemini", "groq", "ollama"]

    missing_resp = await api_client.get(f"/api/v1/tailor/{uuid.uuid4()}")
    assert missing_resp.status_code == 404

    profile_resp = await api_client.post(
        "/api/v1/master-profiles",
        json={
            "profile_name": "Dados",
            "target_role": "Engenheiro de Dados",
            "is_default": True,
            "full_name": "Maria Souza",
            "email": "maria@example.com",
            "phone": "+55 11 97777-6666",
            "location": "Belo Horizonte, MG",
            "base_summary": "Engenharia de dados com Python e SQL.",
        },
    )
    assert profile_resp.status_code == 201

    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Data Corp", title="Engenheiro de Dados"),
        source=JobSource.LINKEDIN,
        title="Engenheiro de Dados",
        company_name="Data Corp",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        url="https://linkedin.com/jobs/view/99",
        description_raw="SQL e Python para pipelines analiticos.",
        extracted_keywords={"skills": ["Python", "SQL"]},
        ats_score=50,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    async def fail_all_llms(**_kwargs: object) -> LLMResult:
        raise LLMRouterError(
            "Sem provedores configurados",
            attempts=[{"provider": "gemini", "status": "falha", "detail": "sem chave"}],
        )

    monkeypatch.setattr("app.services.tailor_service.generate_structured_json", fail_all_llms)

    err_resp = await api_client.post(
        "/api/v1/tailor/generate",
        json={"job_posting_id": str(job.id)},
    )
    assert err_resp.status_code == 503
    assert "Sem provedores configurados" in err_resp.json()["detail"]


@pytest.mark.asyncio
async def test_tailor_preserves_target_language_en_across_patch_and_downloads(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile_resp = await api_client.post(
        "/api/v1/master-profiles",
        json={
            "profile_name": "Global Backend",
            "target_role": "Senior Python Engineer",
            "is_default": True,
            "full_name": "Joao Silva",
            "email": "joao@example.com",
            "phone": "+55 11 98888-7777",
            "location": "Sao Paulo, Brazil",
            "base_summary": "Backend Engineer working with Python, FastAPI and PostgreSQL.",
            "experiences": [
                {
                    "company": "GlobalPay",
                    "role": "Backend Engineer",
                    "start_date": "2023-01",
                    "is_current": True,
                    "technologies": ["Python", "FastAPI", "PostgreSQL"],
                    "bullets": ["Built asynchronous REST APIs with FastAPI and PostgreSQL."],
                }
            ],
            "skills": {"languages": ["Python", "SQL"], "frameworks": ["FastAPI"]},
        },
    )
    assert profile_resp.status_code == 201

    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="RemoteUS", title="Senior Python Engineer"),
        source=JobSource.LINKEDIN,
        title="Senior Python Engineer",
        company_name="RemoteUS",
        location="Remote",
        work_model=WorkModel.REMOTE,
        url="https://linkedin.com/jobs/view/777",
        description_raw="Python, FastAPI, PostgreSQL.",
        extracted_keywords=extract_job_keywords(
            "Senior Python Engineer", "Python, FastAPI, PostgreSQL."
        ),
        ats_score=85,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    async def fake_llm(**_kwargs: object) -> LLMResult:
        return LLMResult(
            provider_used="gemini-3.6-flash",
            attempts=[{"provider": "gemini", "status": "sucesso"}],
            payload={
                "headline": "Senior Python Engineer",
                "summary": "Backend Engineer working with Python, FastAPI and PostgreSQL.",
                "selected_experiences": [
                    {
                        "source_index": 0,
                        "technologies": ["Python", "FastAPI", "PostgreSQL"],
                        "bullets": ["Built asynchronous REST APIs with FastAPI and PostgreSQL."],
                    }
                ],
                "highlighted_skills": ["Python", "FastAPI", "PostgreSQL"],
                "recruiter_pitch": "Hello! Strong Python and FastAPI background.",
                "why_company_answer": "Excited about RemoteUS scale.",
            },
        )

    monkeypatch.setattr("app.services.tailor_service.generate_structured_json", fake_llm)

    gen_resp = await api_client.post(
        "/api/v1/tailor/generate",
        json={"job_posting_id": str(job.id), "target_language": "en"},
    )
    assert gen_resp.status_code == 201
    created = gen_resp.json()
    resume_id = created["id"]
    assert created["tailored_content"]["target_language"] == "en"
    assert "PROFESSIONAL SUMMARY" in created["html_preview"]

    updated_content = dict(created["tailored_content"])
    updated_content["summary"] = (
        "Senior Backend Engineer focused on Python, FastAPI and PostgreSQL."
    )
    patch_resp = await api_client.patch(
        f"/api/v1/tailor/{resume_id}",
        json={"tailored_content": updated_content},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["tailored_content"]["target_language"] == "en"
    assert "PROFESSIONAL SUMMARY" in patched["html_preview"]
    assert "RESUMO PROFISSIONAL" not in patched["html_preview"]

    # Forca regeneracao sob demanda no download verificando idioma 'en' no DOCX
    Path(patched["docx_path"]).unlink()
    docx_resp = await api_client.get(f"/api/v1/tailor/{resume_id}/download/docx")
    assert docx_resp.status_code == 200
    doc = Document(io.BytesIO(docx_resp.content))
    docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "PROFESSIONAL SUMMARY" in docx_text
    assert "RESUMO PROFISSIONAL" not in docx_text


@pytest.mark.asyncio
async def test_tailor_ats_breakdown_optimize_promote_restore_and_templates(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valida 4 pilares ATS, /optimize-ats, /promote-skill, /restore-ai-version e 3 estilos."""
    reset_llm_telemetry()

    profile_resp = await api_client.post(
        "/api/v1/master-profiles",
        json={
            "profile_name": "Backend Full",
            "target_role": "Desenvolvedor Backend",
            "is_default": True,
            "full_name": "Carla Mendes",
            "email": "carla@example.com",
            "phone": "+55 11 99111-2222",
            "location": "São Paulo, SP",
            "base_summary": "Desenvolvedora Backend com Python e SQL.",
            "experiences": [
                {
                    "company": "PayFlow",
                    "role": "Desenvolvedora Backend Pleno",
                    "start_date": "2022-01",
                    "is_current": True,
                    "location": "Remoto",
                    "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
                    "bullets": [
                        "Construiu APIs REST em Python e FastAPI com cache em Redis.",
                        "Otimizou consultas em PostgreSQL reduzindo latência em 35%.",
                    ],
                }
            ],
            "education": [
                {
                    "institution": "USP",
                    "degree": "Bacharelado",
                    "field": "Sistemas de Informação",
                    "start_date": "2018",
                    "end_date": "2021",
                }
            ],
            "skills": {
                "languages": ["Python", "SQL"],
                "frameworks": ["FastAPI"],
                "databases": ["PostgreSQL", "Redis"],
                "devops": ["Docker"],
            },
        },
    )
    assert profile_resp.status_code == 201
    profile_id = profile_resp.json()["id"]

    desc = (
        "Buscamos Desenvolvedor Backend Python Sênior com experiência em FastAPI, "
        "PostgreSQL, Docker, Redis, Kafka e Kubernetes."
    )
    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="BankScale", title="Dev Backend Python Sênior"),
        source=JobSource.GUPY,
        title="Dev Backend Python Sênior",
        company_name="BankScale",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        seniority="Sênior",
        url="https://bankscale.gupy.io/jobs/88",
        description_raw=desc,
        extracted_keywords=extract_job_keywords("Dev Backend Python Sênior", desc),
        ats_score=65,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    llm_responses = iter(
        [
            # 1a chamada: /generate com resumo curto e apenas parte das skills destacadas
            LLMResult(
                provider_used="gemini:gemini-4-hydrogen",
                attempts=[{"provider": "gemini", "status": "sucesso"}],
                payload={
                    "headline": "Desenvolvedora de Software",
                    "summary": "Profissional com experiência em Python.",
                    "selected_experiences": [
                        {
                            "source_index": 0,
                            "technologies": ["Python"],
                            "bullets": [
                                "Construiu APIs REST em Python e FastAPI com cache em Redis."
                            ],
                        }
                    ],
                    "highlighted_skills": ["Python"],
                    "recruiter_pitch": "Olá! Tenho experiência com Python e FastAPI.",
                    "why_company_answer": "Admiro os desafios de escala da BankScale.",
                },
            ),
            # 2a chamada: /optimize-ats destaca skills reais e tenta injetar Kafka + 99%
            LLMResult(
                provider_used="groq:qwen/qwen3.8-27b",
                attempts=[{"provider": "groq", "status": "sucesso"}],
                payload={
                    "headline": "Desenvolvedora Backend Python Sênior | FastAPI & PostgreSQL",
                    "summary": (
                        "Desenvolvedora Backend Python Sênior com FastAPI, PostgreSQL, "
                        "Docker e Redis reduzindo latência em 35%. "
                        "Também dominou Kafka aumentando lucros em 99%."
                    ),
                    "selected_experiences": [
                        {
                            "source_index": 0,
                            "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
                            "bullets": [
                                "Construiu APIs REST em Python e FastAPI com cache em Redis.",
                                "Otimizou consultas em PostgreSQL reduzindo latência em 35%.",
                            ],
                        }
                    ],
                    "highlighted_skills": [
                        "Python",
                        "FastAPI",
                        "PostgreSQL",
                        "Docker",
                        "Redis",
                        "Kafka",
                    ],
                },
            ),
        ]
    )

    async def fake_generate_structured_json(**_kwargs: object) -> LLMResult:
        return next(llm_responses)

    monkeypatch.setattr(
        "app.services.tailor_service.generate_structured_json",
        fake_generate_structured_json,
    )

    # 1. Geracao inicial com template 'classic' e verificacao dos 4 pilares ATS
    gen_resp = await api_client.post(
        "/api/v1/tailor/generate",
        json={
            "job_posting_id": str(job.id),
            "master_profile_id": profile_id,
            "target_language": "pt-BR",
            "template_style": "classic",
        },
    )
    assert gen_resp.status_code == 201
    initial = gen_resp.json()
    resume_id = initial["id"]
    initial_content_snapshot = copy.deepcopy(initial["tailored_content"])

    assert initial["can_restore_ai_version"] is True
    assert initial["tailored_content"]["template_style"] == "classic"
    breakdown_init = initial["ats_breakdown_after"]
    for pillar in (
        "hard_skills_score",
        "title_match_score",
        "domain_keywords_score",
        "structure_score",
    ):
        assert 0.0 <= breakdown_init[pillar] <= 100.0
    assert isinstance(breakdown_init["recommendations"], list)

    # 2. Otimizacao ATS factual mantem grounding e preserva initial_tailored_content
    opt_resp = await api_client.post(
        f"/api/v1/tailor/{resume_id}/optimize-ats",
        json={"focus_instructions": "Destacar Docker e Redis", "preserve_manual_edits": True},
    )
    assert opt_resp.status_code == 200
    optimized = opt_resp.json()

    assert optimized["can_restore_ai_version"] is True
    assert optimized["ats_score_after"] >= initial["ats_score_after"]
    assert "Docker" in optimized["tailored_content"]["highlighted_skills"]
    assert "Redis" in optimized["tailored_content"]["highlighted_skills"]
    assert "Kafka" not in optimized["tailored_content"]["highlighted_skills"]
    assert "Kafka" not in optimized["tailored_content"]["summary"]
    assert "99%" not in optimized["tailored_content"]["summary"]
    assert len(optimized["tailored_content"]["anti_hallucination_warnings"]) >= 1

    # Confirma no banco que initial_tailored_content nao foi sobrescrito pela otimizacao
    db_entity = await db_session.get(TailoredResume, uuid.UUID(resume_id))
    assert db_entity is not None
    assert db_entity.initial_tailored_content == initial_content_snapshot

    # 3. /promote-skill exige confirmed_real_experience=True (HTTP 422 se False ou omitido)
    reject_false = await api_client.post(
        f"/api/v1/tailor/{resume_id}/promote-skill",
        json={
            "skill": "Kafka",
            "category": "tools",
            "sync_to_master_profile": True,
            "confirmed_real_experience": False,
        },
    )
    assert reject_false.status_code == 422

    reject_omitted = await api_client.post(
        f"/api/v1/tailor/{resume_id}/promote-skill",
        json={"skill": "Kafka", "category": "tools"},
    )
    assert reject_omitted.status_code == 422

    # Promocao sem sincronizar ao MasterProfile
    promote_nosync = await api_client.post(
        f"/api/v1/tailor/{resume_id}/promote-skill",
        json={
            "skill": "Kubernetes",
            "category": "devops",
            "sync_to_master_profile": False,
            "confirmed_real_experience": True,
        },
    )
    assert promote_nosync.status_code == 200
    nosync_data = promote_nosync.json()
    assert "Kubernetes" in nosync_data["tailored_content"]["highlighted_skills"]
    assert "Kubernetes" in nosync_data["tailored_content"]["skills"]["devops"]

    # Promocao sincronizando ao MasterProfile
    promote_sync = await api_client.post(
        f"/api/v1/tailor/{resume_id}/promote-skill",
        json={
            "skill": "Kafka",
            "category": "tools",
            "sync_to_master_profile": True,
            "confirmed_real_experience": True,
        },
    )
    assert promote_sync.status_code == 200
    promoted = promote_sync.json()
    assert "Kafka" in promoted["tailored_content"]["highlighted_skills"]
    assert "Kafka" in promoted["tailored_content"]["skills"]["tools"]
    assert "Kafka" not in promoted["missing_skills_after"]
    assert promoted["ats_score_after"] > initial["ats_score_after"]

    profile_after = (await api_client.get(f"/api/v1/master-profiles/{profile_id}")).json()
    assert "Kafka" in profile_after["skills"]["tools"]
    assert "Kubernetes" not in profile_after["skills"]["devops"]

    # 4. /restore-ai-version retorna ao snapshot inicial da IA e recalcula ATS
    restore_resp = await api_client.post(f"/api/v1/tailor/{resume_id}/restore-ai-version")
    assert restore_resp.status_code == 200
    restored = restore_resp.json()
    assert restored["tailored_content"] == initial_content_snapshot
    assert restored["ats_score_after"] == initial["ats_score_after"]
    assert restored["ats_breakdown_after"] == initial["ats_breakdown_after"]

    # 5. Os 3 templates ATS-Clean ('classic', 'compact', 'modern') em HTML/PDF/DOCX coluna unica
    for style in ("classic", "compact", "modern"):
        styled_content = copy.deepcopy(restored["tailored_content"])
        styled_content["template_style"] = style
        style_patch = await api_client.patch(
            f"/api/v1/tailor/{resume_id}",
            json={"tailored_content": styled_content, "regenerate_files": True},
        )
        assert style_patch.status_code == 200
        styled = style_patch.json()
        assert styled["tailored_content"]["template_style"] == style
        assert f'data-template-style="{style}"' in styled["html_preview"]
        assert f"ats-resume--{style}" in styled["html_preview"]

        pdf_resp = await api_client.get(f"/api/v1/tailor/{resume_id}/download/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF")
        with pdfplumber.open(io.BytesIO(pdf_resp.content)) as pdf:
            pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        assert "Carla Mendes" in pdf_text

        docx_resp = await api_client.get(f"/api/v1/tailor/{resume_id}/download/docx")
        assert docx_resp.status_code == 200
        doc = Document(io.BytesIO(docx_resp.content))
        assert len(doc.tables) == 0
        docx_text = "\n".join(p.text for p in doc.paragraphs)
        assert "Carla Mendes" in docx_text

    # 6. Caso legado sem initial_tailored_content retorna HTTP 409 ao tentar restaurar
    db_entity_legacy = await db_session.get(TailoredResume, uuid.UUID(resume_id))
    assert db_entity_legacy is not None
    db_entity_legacy.initial_tailored_content = None
    await db_session.commit()

    legacy_restore = await api_client.post(f"/api/v1/tailor/{resume_id}/restore-ai-version")
    assert legacy_restore.status_code == 409
