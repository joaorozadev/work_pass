"""Geracao factual de roteiro de preparacao para entrevistas ancorado no MasterProfile."""

from __future__ import annotations

import json
import uuid
from typing import Any, Literal

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.base import utc_now
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.models.tailored_resume import TailoredResume
from app.schemas.application import (
    InterviewPrepGenerateRequest,
    InterviewPrepRead,
    InterviewQuestionItem,
)
from app.services import llm_router
from app.services.application_service import get_application_entity_or_404
from app.services.ats_scorer import (
    collect_profile_skills,
    extract_job_keywords,
    score_job_against_profile,
)
from app.services.collectors.deduplicator import strip_accents_lower
from app.services.collectors.orchestrator import resolve_target_profile
from app.services.llm_router import LLMRouterError
from app.services.master_profile_service import get_master_profile_or_404
from app.services.tailor_service import (
    _extract_profile_metric_tokens,
    _sanitize_supporting_text,
)

InterviewCategory = Literal["tecnica", "comportamental", "projeto", "negocio"]

# Mantem compatibilidade com monkeypatch tanto em llm_router quanto neste modulo.
_ORIG_GENERATE_STRUCTURED_JSON = llm_router.generate_structured_json
generate_structured_json = _ORIG_GENERATE_STRUCTURED_JSON

_CATEGORY_ALIASES: dict[str, InterviewCategory] = {
    "tecnica": "tecnica",
    "tecnico": "tecnica",
    "technical": "tecnica",
    "tech": "tecnica",
    "comportamental": "comportamental",
    "comportamento": "comportamental",
    "behavioral": "comportamental",
    "behavioural": "comportamental",
    "soft": "comportamental",
    "projeto": "projeto",
    "projetos": "projeto",
    "project": "projeto",
    "negocio": "negocio",
    "negocios": "negocio",
    "business": "negocio",
    "produto": "negocio",
}

_GENERIC_REF_TOKENS = frozenset({"perfil mestre", "nenhuma", "none", "n/a", "-", "geral"})

_DEFAULT_RECRUITER_QUESTIONS: tuple[str, ...] = (
    "Quais serao os principais desafios e entregas esperadas nos primeiros 90 dias nesta funcao?",
    "Como esta estruturado o time e quais sao as proximas etapas deste processo seletivo?",
    "Quais criterios tecnicos e de colaboracao diferenciam quem se destaca nesta area?",
)


async def _resolve_interview_profile(
    session: AsyncSession,
    *,
    application: Application,
    requested_profile_id: uuid.UUID | None,
) -> MasterProfile:
    """Resolve Perfil Mestre na ordem: payload -> card -> ultimo CV adaptado -> padrao."""
    if requested_profile_id is not None:
        return await get_master_profile_or_404(session, requested_profile_id)

    if application.master_profile_id is not None:
        linked_profile = await session.get(MasterProfile, application.master_profile_id)
        if linked_profile is not None:
            return linked_profile

    latest_resume_stmt = (
        select(TailoredResume.master_profile_id)
        .where(
            TailoredResume.application_id == application.id,
            TailoredResume.master_profile_id.is_not(None),
        )
        .order_by(TailoredResume.created_at.desc())
        .limit(1)
    )
    latest_profile_id = (await session.execute(latest_resume_stmt)).scalar_one_or_none()
    if latest_profile_id is not None:
        resume_profile = await session.get(MasterProfile, latest_profile_id)
        if resume_profile is not None:
            return resume_profile

    default_profile = await resolve_target_profile(session, None)
    if default_profile is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cadastre ao menos um Perfil Mestre antes de gerar "
                "a preparacao para entrevista."
            ),
        )
    return default_profile


def _build_interview_prompts(
    *,
    profile: MasterProfile,
    company_name: str,
    role_title: str,
    platform: str | None,
    job_description: str,
    application_notes: str | None,
    focus_notes: str | None,
    matched_skills: list[str],
    missing_skills: list[str],
) -> tuple[str, str]:
    system_prompt = (
        "Voce e um mentor de carreira e preparador de entrevistas para o mercado brasileiro. "
        "REGRAS INVIOLAVEIS DE INTEGRIDADE (ANTI-ALUCINACAO):\n"
        "1. O Perfil Mestre JSON fornecido e a UNICA fonte da verdade sobre o candidato.\n"
        "2. JAMAIS invente empresas, cargos, projetos, formacoes, certificacoes, metricas "
        "numericas ou tecnologias que nao existam no Perfil Mestre dentro de "
        "'suggested_star_outline' ou 'grounded_experience_ref'.\n"
        "3. JAMAIS sugira que o candidato afirme dominar habilidades listadas em 'missing_skills'. "
        "Quando houver lacunas reais, oriente em 'gaps_preparation_tips' como responder com "
        "transparencia, destacando fundamentos transferiveis e disposicao de aprendizado.\n"
        "4. Responda EXCLUSIVAMENTE em Portugues do Brasil (PT-BR) e retorne um unico objeto JSON "
        'valido com as chaves: "role_summary" (string), '
        '"questions" (lista com exatamente 6 itens), '
        '"questions_to_ask_recruiter" (lista com 3 a 5 perguntas estrategicas) e '
        '"gaps_preparation_tips" (lista com dicas objetivas).\n'
        "5. Cada item de 'questions' deve conter: "
        '"category" (um de: "tecnica", "comportamental", "projeto", "negocio"), '
        '"question", "why_asked", "suggested_star_outline" e "grounded_experience_ref" '
        "(nome real da empresa/cargo ou projeto do Perfil Mestre, ou null)."
    )

    profile_facts = {
        "profile_name": profile.profile_name,
        "target_role": profile.target_role,
        "base_summary": profile.base_summary,
        "experiences": profile.experiences or [],
        "skills": profile.skills or {},
        "projects": profile.projects or [],
        "education": profile.education or [],
        "certifications": profile.certifications or [],
    }

    notes_section = (
        f"Notas salvas na candidatura: {application_notes}\n" if application_notes else ""
    )
    focus_section = f"Foco solicitado pelo candidato: {focus_notes}\n" if focus_notes else ""

    user_prompt = (
        "=== CONTEXTO DA VAGA E CANDIDATURA ===\n"
        f"Empresa: {company_name}\n"
        f"Cargo: {role_title}\n"
        f"Plataforma: {platform or 'Nao informada'}\n"
        f"Competencias comprovadas aderentes: {matched_skills}\n"
        f"Lacunas reais da vaga (nao simular experiencia): {missing_skills}\n"
        f"{notes_section}"
        f"{focus_section}"
        f"Descricao da vaga:\n{job_description[:6000]}\n\n"
        "=== PERFIL MESTRE CANONICO (FONTE UNICA DA VERDADE) ===\n"
        f"{json.dumps(profile_facts, ensure_ascii=False)}\n\n"
        "Gere exatamente 6 perguntas cobrindo equilibradamente as categorias "
        "'tecnica', 'comportamental', 'projeto' e 'negocio', com roteiros STAR 100% ancorados "
        "nos fatos reais do Perfil Mestre e pelo menos 3 perguntas estrategicas para fazer ao "
        "recrutador."
    )
    return system_prompt, user_prompt


def _normalize_category(raw_category: Any) -> InterviewCategory:
    norm = strip_accents_lower(str(raw_category or ""))
    return _CATEGORY_ALIASES.get(norm, "tecnica")


def _coerce_text(raw_value: Any) -> str:
    if isinstance(raw_value, dict):
        return " | ".join(f"{k}: {v}" for k, v in raw_value.items() if str(v).strip()).strip()
    if isinstance(raw_value, list):
        return " ".join(str(item).strip() for item in raw_value if str(item).strip()).strip()
    return str(raw_value or "").strip()


def _extract_real_reference_terms(profile: MasterProfile) -> set[str]:
    terms: set[str] = set()
    for exp in profile.experiences or []:
        if isinstance(exp, dict):
            for key in ("company", "role"):
                val = strip_accents_lower(str(exp.get(key) or ""))
                if val:
                    terms.add(val)
    for proj in profile.projects or []:
        if isinstance(proj, dict):
            val = strip_accents_lower(str(proj.get("name") or ""))
            if val:
                terms.add(val)
    for edu in profile.education or []:
        if isinstance(edu, dict):
            val = strip_accents_lower(str(edu.get("institution") or ""))
            if val:
                terms.add(val)
    return terms


def _validate_experience_ref(
    raw_ref: Any,
    *,
    question_idx: int,
    real_terms: set[str],
    warnings: list[str],
) -> str | None:
    ref = str(raw_ref or "").strip()
    if not ref:
        return None
    ref_norm = strip_accents_lower(ref)
    if ref_norm in _GENERIC_REF_TOKENS:
        return None
    if any(term in ref_norm or (len(ref_norm) >= 3 and ref_norm in term) for term in real_terms):
        return ref[:240]
    warnings.append(
        f"Referencia de experiencia '{ref}' removida na pergunta {question_idx} "
        "por nao constar no Perfil Mestre."
    )
    return None


def _clean_string_list(raw_items: Any) -> list[str]:
    if not isinstance(raw_items, list):
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        text = str(item or "").strip()
        if not text:
            continue
        key = text.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return cleaned


def _validate_and_ground_interview_prep(
    *,
    llm_payload: dict[str, Any],
    provider_used: str,
    profile: MasterProfile,
    company_name: str,
    role_title: str,
    matched_skills: list[str],
    missing_skills: list[str],
) -> InterviewPrepRead:
    warnings: list[str] = []
    factual_canonical = collect_profile_skills(profile)
    factual_metrics = _extract_profile_metric_tokens(profile)
    real_terms = _extract_real_reference_terms(profile)

    role_summary = _coerce_text(llm_payload.get("role_summary"))
    if not role_summary:
        skills_note = (
            f" com aderencia comprovada em {', '.join(matched_skills[:4])}"
            if matched_skills
            else ""
        )
        role_summary = (
            f"Preparacao focada na vaga de {role_title} na empresa {company_name}{skills_note}."
        )

    raw_questions = llm_payload.get("questions")
    questions: list[InterviewQuestionItem] = []
    if isinstance(raw_questions, list):
        for raw_item in raw_questions:
            if not isinstance(raw_item, dict):
                continue
            question_text = _coerce_text(raw_item.get("question"))
            if not question_text:
                continue
            why_asked = _coerce_text(raw_item.get("why_asked")) or (
                "Avalia aderencia tecnica, clareza de comunicacao e resolucao de problemas."
            )
            idx = len(questions) + 1
            safe_ref = _validate_experience_ref(
                raw_item.get("grounded_experience_ref"),
                question_idx=idx,
                real_terms=real_terms,
                warnings=warnings,
            )
            raw_outline = _coerce_text(raw_item.get("suggested_star_outline"))
            safe_lines: list[str] = []
            for line in raw_outline.splitlines():
                clean_line = line.strip()
                if not clean_line:
                    continue
                sanitized_line = _sanitize_supporting_text(
                    clean_line,
                    field_label=f"roteiro STAR da pergunta {idx}",
                    factual_canonical=factual_canonical,
                    factual_metrics=factual_metrics,
                    warnings=warnings,
                )
                if sanitized_line:
                    safe_lines.append(sanitized_line)
            sanitized_outline = "\n".join(safe_lines).strip()
            if not sanitized_outline:
                ref_hint = f" ({safe_ref})" if safe_ref else ""
                sanitized_outline = (
                    f"Estruture sua resposta no metodo STAR{ref_hint} usando apenas "
                    "experiencias e resultados reais registrados no seu Perfil Mestre."
                )

            questions.append(
                InterviewQuestionItem(
                    category=_normalize_category(raw_item.get("category")),
                    question=question_text,
                    why_asked=why_asked,
                    suggested_star_outline=sanitized_outline,
                    grounded_experience_ref=safe_ref,
                )
            )
            if len(questions) >= 6:
                break

    if not questions:
        skills_text = (
            ", ".join(matched_skills[:4]) if matched_skills else "sua trajetoria principal"
        )
        questions.append(
            InterviewQuestionItem(
                category="tecnica",
                question=f"Como sua experiencia atual contribui para os desafios de {role_title}?",
                why_asked=(
                    "Verifica dominio pratico dos requisitos da vaga e capacidade de entrega."
                ),
                suggested_star_outline=(
                    "Apresente um caso real no formato STAR (Situacao, Tarefa, Acao e Resultado) "
                    f"destacando {skills_text} a partir do seu Perfil Mestre."
                ),
                grounded_experience_ref=None,
            )
        )

    questions_to_ask = _clean_string_list(llm_payload.get("questions_to_ask_recruiter"))
    if not questions_to_ask:
        questions_to_ask = list(_DEFAULT_RECRUITER_QUESTIONS)

    gaps_tips = _clean_string_list(llm_payload.get("gaps_preparation_tips"))
    if not gaps_tips and missing_skills:
        top_missing = ", ".join(missing_skills[:5])
        gaps_tips.append(
            f"Para lacunas identificadas ({top_missing}), seja transparente sobre seu nivel atual "
            "e conecte com fundamentos equivalentes que voce ja domina na pratica."
        )

    return InterviewPrepRead(
        generated_at=utc_now(),
        llm_provider_used=provider_used,
        role_summary=role_summary,
        questions=questions,
        questions_to_ask_recruiter=questions_to_ask,
        gaps_preparation_tips=gaps_tips,
        anti_hallucination_warnings=list(dict.fromkeys(warnings)),
    )


async def generate_interview_prep(
    session: AsyncSession,
    application_id: uuid.UUID,
    payload: InterviewPrepGenerateRequest | None = None,
    *,
    llm_transport: httpx.AsyncBaseTransport | None = None,
) -> InterviewPrepRead:
    """Gera e persiste roteiro de preparacao para entrevista ancorado no Perfil Mestre."""
    req = payload or InterviewPrepGenerateRequest()
    application = await get_application_entity_or_404(session, application_id, with_relations=False)
    job = (
        await session.get(JobPosting, application.job_posting_id)
        if application.job_posting_id is not None
        else None
    )
    profile = await _resolve_interview_profile(
        session,
        application=application,
        requested_profile_id=req.master_profile_id,
    )

    company_name = job.company_name if job is not None else application.company_name
    role_title = job.title if job is not None else application.role_title
    job_description = (
        job.description_raw
        if job is not None
        else (application.notes or f"{application.role_title} - {application.company_name}")
    )
    keywords = (
        dict(job.extracted_keywords or {})
        if job is not None and job.extracted_keywords
        else extract_job_keywords(role_title, job_description)
    )
    _, breakdown, _ = score_job_against_profile(
        title=role_title,
        description_raw=job_description,
        profile=profile,
        preextracted_keywords=keywords,
    )
    matched_skills = list(breakdown.get("matched_skills") or [])
    missing_skills = list(breakdown.get("missing_skills") or [])

    sys_prompt, usr_prompt = _build_interview_prompts(
        profile=profile,
        company_name=company_name,
        role_title=role_title,
        platform=application.platform,
        job_description=job_description,
        application_notes=application.notes,
        focus_notes=req.focus_notes,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
    )

    llm_fn = (
        generate_structured_json
        if generate_structured_json is not _ORIG_GENERATE_STRUCTURED_JSON
        else llm_router.generate_structured_json
    )
    try:
        llm_res = await llm_fn(
            system_prompt=sys_prompt,
            user_prompt=usr_prompt,
            transport=llm_transport,
        )
    except LLMRouterError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    prep = _validate_and_ground_interview_prep(
        llm_payload=llm_res.payload,
        provider_used=llm_res.provider_used,
        profile=profile,
        company_name=company_name,
        role_title=role_title,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
    )
    application.interview_prep = prep.model_dump(mode="json")
    await session.commit()
    return prep


async def get_interview_prep(
    session: AsyncSession,
    application_id: uuid.UUID,
) -> InterviewPrepRead:
    """Retorna o roteiro de preparacao salvo na candidatura ou HTTP 404 se inexistente."""
    application = await get_application_entity_or_404(session, application_id, with_relations=False)
    if not application.interview_prep:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhum roteiro de entrevista foi gerado para esta candidatura ainda.",
        )
    return InterviewPrepRead.model_validate(application.interview_prep)
