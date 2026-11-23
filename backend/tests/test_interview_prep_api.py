"""Testes de integracao do Preparador de Entrevistas factual (/interview-prep)."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.services.ats_scorer import extract_job_keywords
from app.services.collectors.deduplicator import compute_dedup_hash
from app.services.llm_router import LLMResult


@pytest.mark.asyncio
async def test_interview_prep_requires_master_profile(
    api_client: httpx.AsyncClient,
) -> None:
    """Sem Perfil Mestre cadastrado, POST /interview-prep deve retornar HTTP 400."""
    app_resp = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Empresa Teste",
            "role_title": "Desenvolvedor Backend",
            "status": "INTERVIEW",
        },
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]

    before_get = await api_client.get(f"/api/v1/applications/{app_id}/interview-prep")
    assert before_get.status_code == 404

    err_post = await api_client.post(f"/api/v1/applications/{app_id}/interview-prep")
    assert err_post.status_code == 400
    assert "Perfil Mestre" in err_post.json()["detail"]


@pytest.mark.asyncio
async def test_interview_prep_generation_anti_hallucination_and_persistence(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Valida 404 inicial, 4 categorias, STAR, avisos anti-alucinacao e persistencia JSONB."""
    profile_resp = await api_client.post(
        "/api/v1/master-profiles",
        json={
            "profile_name": "Backend Python",
            "target_role": "Desenvolvedor Backend Python",
            "is_default": True,
            "full_name": "João da Conceição",
            "email": "joao@example.com",
            "phone": "+55 11 98888-7777",
            "location": "São Paulo, SP",
            "base_summary": "Desenvolvedor Backend com Python, FastAPI e PostgreSQL.",
            "experiences": [
                {
                    "company": "Empresa Real",
                    "role": "Desenvolvedor Backend Pleno",
                    "start_date": "2022-05",
                    "is_current": True,
                    "technologies": ["Python", "FastAPI", "PostgreSQL"],
                    "bullets": [
                        "Construiu APIs assíncronas em FastAPI reduzindo latência em 40%.",
                        "Otimizou índices e consultas SQL em PostgreSQL.",
                    ],
                }
            ],
            "projects": [
                {
                    "name": "WorkPass",
                    "role": "Criador",
                    "technologies": ["Python", "FastAPI", "React"],
                    "description": "Plataforma local-first para busca e adaptação de currículos.",
                    "highlights": ["Score ATS determinístico em Python puro."],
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

    desc = (
        "Vaga Backend Python com FastAPI, PostgreSQL e integrações de pagamento. "
        "Desejável conhecimento em Kubernetes."
    )
    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Pagamentos BR", title="Backend Python Sênior"),
        source=JobSource.GUPY,
        title="Backend Python Sênior",
        company_name="Pagamentos BR",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        url="https://pagamentosbr.gupy.io/jobs/10",
        description_raw=desc,
        extracted_keywords=extract_job_keywords("Backend Python Sênior", desc),
        ats_score=82,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    app_resp = await api_client.post(
        "/api/v1/applications",
        json={
            "job_posting_id": str(job.id),
            "master_profile_id": profile_id,
            "company_name": "Pagamentos BR",
            "role_title": "Backend Python Sênior",
            "platform": "Gupy",
            "status": "INTERVIEW",
            "notes": "Entrevista com liderança técnica.",
        },
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]

    # 1. GET antes de gerar deve retornar HTTP 404
    pre_get = await api_client.get(f"/api/v1/applications/{app_id}/interview-prep")
    assert pre_get.status_code == 404

    # 2. Mock do llm_router tentando injetar referencia, skill e metrica inventadas
    async def fake_generate_structured_json(**_kwargs: object) -> LLMResult:
        return LLMResult(
            provider_used="gemini:gemini-4-hydrogen",
            attempts=[{"provider": "gemini", "status": "sucesso"}],
            payload={
                "role_summary": (
                    "Preparação estratégica para Backend Python Sênior na Pagamentos BR."
                ),
                "questions": [
                    {
                        "category": "tecnica",
                        "question": "Como você otimizou performance em APIs Python e PostgreSQL?",
                        "why_asked": "Avaliar domínio de backend assíncrono e banco relacional.",
                        "suggested_star_outline": (
                            "Situação: APIs com gargalo na Empresa Real.\n"
                            "Ação: Refatorei endpoints com FastAPI e consultas SQL em PostgreSQL.\n"
                            "Resultado: Reduzi latência em 40%."
                        ),
                        "grounded_experience_ref": "Empresa Real",
                    },
                    {
                        "category": "comportamental",
                        "question": "Conte sobre um desafio técnico complexo que você resolveu.",
                        "why_asked": "Medir resolução de problemas e comunicação.",
                        "suggested_star_outline": (
                            "Atuei na refatoração de serviços em Python e FastAPI.\n"
                            "Operei clusters em Kubernetes em produção.\n"
                            "Aumentei a conversão de vendas em 99%."
                        ),
                        "grounded_experience_ref": "Google Inventado",
                    },
                    {
                        "category": "projeto",
                        "question": "Qual decisão de arquitetura você destaca no projeto WorkPass?",
                        "why_asked": "Explorar autonomia técnica e trade-offs de projeto.",
                        "suggested_star_outline": (
                            "No WorkPass implementei motor determinístico em Python com FastAPI."
                        ),
                        "grounded_experience_ref": "WorkPass",
                    },
                    {
                        "category": "negocio",
                        "question": (
                            "Como você prioriza entregas técnicas frente a prazos de negócio?"
                        ),
                        "why_asked": "Verificar visão de produto e impacto.",
                        "suggested_star_outline": (
                            "Como Desenvolvedor Backend Pleno, priorizei rotas críticas "
                            "usando PostgreSQL para garantir estabilidade."
                        ),
                        "grounded_experience_ref": "Desenvolvedor Backend Pleno",
                    },
                    {
                        "category": "tecnica",
                        "question": "Como você garante segurança e consistência em transações SQL?",
                        "why_asked": "Contexto financeiro exige integridade de dados.",
                        "suggested_star_outline": (
                            "Uso transações explícitas e modelagem relacional sólida em PostgreSQL."
                        ),
                        "grounded_experience_ref": "Empresa Real",
                    },
                    {
                        "category": "comportamental",
                        "question": "Como você lida com tecnologias novas que ainda não dominou?",
                        "why_asked": "Avaliar transparência e curva de aprendizado.",
                        "suggested_star_outline": (
                            "Demonstro abertura sobre lacunas e conecto com base sólida em Python."
                        ),
                        "grounded_experience_ref": None,
                    },
                ],
                "questions_to_ask_recruiter": [
                    "Como está estruturada a equipe de plataforma hoje?",
                    "Quais são os maiores gargalos técnicos dos próximos meses?",
                    "Como funciona o ciclo de code review e observabilidade no time?",
                ],
                "gaps_preparation_tips": [
                    "Sobre Kubernetes, seja transparente e destaque experiência prática com APIs.",
                ],
            },
        )

    monkeypatch.setattr(
        "app.services.llm_router.generate_structured_json",
        fake_generate_structured_json,
    )

    gen_resp = await api_client.post(
        f"/api/v1/applications/{app_id}/interview-prep",
        json={"focus_notes": "Focar em backend financeiro"},
    )
    assert gen_resp.status_code == 200
    generated = gen_resp.json()

    assert generated["llm_provider_used"] == "gemini:gemini-4-hydrogen"
    assert len(generated["questions"]) == 6
    categories = {q["category"] for q in generated["questions"]}
    assert categories == {"tecnica", "comportamental", "projeto", "negocio"}

    # Pergunta 1 preserva referencia e metrica real (40%)
    q1 = generated["questions"][0]
    assert q1["grounded_experience_ref"] == "Empresa Real"
    assert "40%" in q1["suggested_star_outline"]

    # Pergunta 2 remove referencia, skill (Kubernetes) e metrica (99%) inventadas
    q2 = generated["questions"][1]
    assert q2["grounded_experience_ref"] is None
    assert "Kubernetes" not in q2["suggested_star_outline"]
    assert "99%" not in q2["suggested_star_outline"]
    assert "Python" in q2["suggested_star_outline"]

    warnings_joined = " | ".join(generated["anti_hallucination_warnings"])
    assert "Google Inventado" in warnings_joined
    assert "Kubernetes" in warnings_joined
    assert "99%" in warnings_joined

    assert len(generated["questions_to_ask_recruiter"]) == 3
    assert len(generated["gaps_preparation_tips"]) >= 1

    # 3. Persistencia em JSONB: GET subsequente retorna payload identico sem chamar LLM
    async def fail_if_called(**_kwargs: object) -> LLMResult:
        raise AssertionError("GET nao deve invocar LLM novamente")

    monkeypatch.setattr(
        "app.services.llm_router.generate_structured_json",
        fail_if_called,
    )
    persisted_resp = await api_client.get(f"/api/v1/applications/{app_id}/interview-prep")
    assert persisted_resp.status_code == 200
    assert persisted_resp.json() == generated

    detail_resp = await api_client.get(f"/api/v1/applications/{app_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["interview_prep"] == generated
