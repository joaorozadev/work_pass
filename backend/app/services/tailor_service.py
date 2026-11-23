"""Motor de adaptacao anti-alucinacao ancorado exclusivamente no MasterProfile."""

from __future__ import annotations

import asyncio
import copy
import json
import re
import uuid
from typing import Any, Literal

import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.base import utc_now
from app.models.enums import ApplicationStatus
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.models.tailored_resume import TailoredResume
from app.schemas.master_profile import (
    CertificationItem,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    SkillsGroup,
)
from app.schemas.tailored_resume import (
    ResumeTemplateStyle,
    TailoredAtsBreakdown,
    TailoredContentSchema,
    TailoredResumeRead,
    TailoredResumeUpdate,
    TailorGenerateRequest,
    TailorOptimizeAtsRequest,
    TailorPromoteSkillRequest,
)
from app.services.application_service import append_status_transition
from app.services.ats_scorer import (
    build_profile_scoring_context,
    collect_profile_skills,
    extract_canonical_skills,
    extract_job_keywords,
    score_job_against_profile,
)
from app.services.collectors.deduplicator import strip_accents_lower
from app.services.collectors.orchestrator import resolve_target_profile
from app.services.llm_router import LLMRouterError, generate_structured_json
from app.services.resume_exporter import (
    export_tailored_resume_files,
    render_tailored_resume_html,
)

_METRIC_TOKEN_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|(?:x|ms|mil|k|m)\b)",
    flags=re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _is_skill_token_factual(
    token: str,
    factual_raw_tokens: set[str],
    factual_canonical: set[str],
) -> bool:
    norm = strip_accents_lower(token)
    if norm in factual_raw_tokens:
        return True
    canonical_in_token = set(extract_canonical_skills(token))
    return bool(canonical_in_token) and canonical_in_token.issubset(factual_canonical)


def _extract_profile_metric_tokens(profile: MasterProfile) -> set[str]:
    chunks = [profile.base_summary or ""]
    for exp in profile.experiences or []:
        if isinstance(exp, dict):
            chunks.extend(str(b) for b in (exp.get("bullets") or []))
    for proj in profile.projects or []:
        if isinstance(proj, dict):
            chunks.append(str(proj.get("description") or ""))
            chunks.extend(str(h) for h in (proj.get("highlights") or []))
    raw = "\n".join(chunks)
    return {re.sub(r"\s+", "", m.lower()) for m in _METRIC_TOKEN_RE.findall(raw)}


def _extract_profile_raw_skill_tokens(profile: MasterProfile) -> set[str]:
    tokens = {strip_accents_lower(s) for s in collect_profile_skills(profile)}
    for values in (profile.skills or {}).values():
        if isinstance(values, list):
            for v in values:
                norm = strip_accents_lower(str(v))
                if norm:
                    tokens.add(norm)
    for exp in profile.experiences or []:
        if isinstance(exp, dict):
            for tech in exp.get("technologies") or []:
                norm = strip_accents_lower(str(tech))
                if norm:
                    tokens.add(norm)
    for proj in profile.projects or []:
        if isinstance(proj, dict):
            for tech in proj.get("technologies") or []:
                norm = strip_accents_lower(str(tech))
                if norm:
                    tokens.add(norm)
    return tokens


def _text_contains_unverified_skills(text: str, factual_canonical: set[str]) -> list[str]:
    found = extract_canonical_skills(text)
    return [skill for skill in found if skill not in factual_canonical]


def _text_contains_unverified_metrics(text: str, factual_metrics: set[str]) -> list[str]:
    found = [re.sub(r"\s+", "", m.lower()) for m in _METRIC_TOKEN_RE.findall(text)]
    return [m for m in found if m not in factual_metrics]


def _build_profile_facts(profile: MasterProfile) -> dict[str, Any]:
    """Serializa fatos canonicos do Perfil Mestre com indices de experiencias."""
    return {
        "target_role": profile.target_role,
        "base_summary": profile.base_summary,
        "experiences": [
            {
                "source_index": idx,
                "company": exp.get("company"),
                "role": exp.get("role"),
                "start_date": exp.get("start_date"),
                "end_date": exp.get("end_date"),
                "is_current": exp.get("is_current"),
                "location": exp.get("location"),
                "technologies": exp.get("technologies") or [],
                "bullets": exp.get("bullets") or [],
            }
            for idx, exp in enumerate(profile.experiences or [])
            if isinstance(exp, dict)
        ],
        "skills": profile.skills or {},
        "projects": profile.projects or [],
        "education": profile.education or [],
        "certifications": profile.certifications or [],
    }


def _build_prompts(
    *,
    profile: MasterProfile,
    job_title: str,
    company_name: str,
    job_description: str,
    matched_skills: list[str],
    missing_skills: list[str],
    request: TailorGenerateRequest,
) -> tuple[str, str]:
    lang_instruction = (
        "Português do Brasil (PT-BR)"
        if request.target_language == "pt-BR"
        else "English (US/International ATS standard)"
    )
    system_prompt = (
        "Voce e um especialista em recrutamento tecnico ATS e adaptacao factual de curriculos. "
        "REGRAS INVIOLAVEIS DE INTEGRIDADE (ANTI-ALUCINACAO):\n"
        "1. O Perfil Mestre JSON fornecido e a UNICA fonte da verdade sobre o candidato.\n"
        "2. JAMAIS invente empresas, cargos, periodos, formacoes, certificacoes, metricas "
        "numericas ou tecnologias que nao constem explicitamente no Perfil Mestre.\n"
        "3. JAMAIS adicione qualquer habilidade da lista de lacunas (missing_skills) no resumo, "
        "bullets ou competencias.\n"
        "4. Responda EXCLUSIVAMENTE um objeto JSON valido com as chaves: "
        '"headline", "summary", "selected_experiences" (lista de {"source_index", "technologies", '
        '"bullets"}), "highlighted_skills", "recruiter_pitch" e "why_company_answer".'
    )

    profile_facts = _build_profile_facts(profile)
    extra = (
        f"\nInstrucoes adicionais do candidato: {request.additional_instructions}"
        if request.additional_instructions
        else ""
    )
    user_prompt = (
        f"Idioma de saida do curriculo e mensagens: {lang_instruction}.\n"
        f"Tom de redacao: {request.tone}.\n\n"
        f"=== VAGA ALVO ===\n"
        f"Empresa: {company_name}\n"
        f"Cargo: {job_title}\n"
        f"Skills comprovadas do candidato para destacar: {matched_skills}\n"
        f"Lacunas REAIS (PROIBIDO incluir no curriculo): {missing_skills}\n"
        f"Descricao da vaga:\n{job_description[:6000]}\n\n"
        f"=== PERFIL MESTRE CANONICO (FONTE UNICA DA VERDADE) ===\n"
        f"{json.dumps(profile_facts, ensure_ascii=False)}\n"
        f"{extra}\n\n"
        "Gere o JSON adaptado reescrevendo apenas o headline/summary com fatos reais, "
        "selecionando/reordenando bullets reais das experiencias existentes via source_index, "
        "criando recruiter_pitch (3-4 frases para LinkedIn/Gupy) e why_company_answer."
    )
    return system_prompt, user_prompt


def _map_experiences_to_source_indices(
    current_experiences: list[ExperienceItem],
    profile: MasterProfile,
) -> list[dict[str, Any]]:
    """Associa experiencias editadas do curriculo ao indice canonico do Perfil Mestre."""
    canonical = [exp for exp in (profile.experiences or []) if isinstance(exp, dict)]
    mapped: list[dict[str, Any]] = []
    for exp in current_experiences:
        src_idx: int | None = None
        comp_norm = strip_accents_lower(exp.company)
        role_norm = strip_accents_lower(exp.role)
        for idx, canon in enumerate(canonical):
            if (
                strip_accents_lower(str(canon.get("company") or "")) == comp_norm
                and strip_accents_lower(str(canon.get("role") or "")) == role_norm
            ):
                src_idx = idx
                break
        mapped.append(
            {
                "source_index": src_idx,
                "company": exp.company,
                "role": exp.role,
                "technologies": list(exp.technologies),
                "bullets": list(exp.bullets),
            }
        )
    return mapped


def _build_optimize_prompts(
    *,
    profile: MasterProfile,
    current_content: TailoredContentSchema,
    job_title: str,
    company_name: str,
    job_description: str,
    current_score: int,
    current_breakdown: TailoredAtsBreakdown,
    underhighlighted_skills: list[str],
    proven_domain_keywords: list[str],
    true_missing_skills: list[str],
    factual_metrics: list[str],
    request: TailorOptimizeAtsRequest,
) -> tuple[str, str]:
    lang_instruction = (
        "Português do Brasil (PT-BR)"
        if current_content.target_language == "pt-BR"
        else "English (US/International ATS standard)"
    )
    system_prompt = (
        "Voce e um especialista em recrutamento tecnico ATS e otimizacao factual de curriculos. "
        "REGRAS INVIOLAVEIS DE INTEGRIDADE (ANTI-ALUCINACAO):\n"
        "1. O Perfil Mestre JSON fornecido e a UNICA fonte da verdade sobre o candidato.\n"
        "2. JAMAIS invente empresas, cargos, periodos, formacoes, certificacoes, metricas "
        "numericas ou tecnologias que nao constem explicitamente no Perfil Mestre.\n"
        "3. JAMAIS adicione qualquer habilidade da lista de lacunas reais (true_missing_skills) "
        "no headline, resumo, bullets, tecnologias ou highlighted_skills.\n"
        "4. Responda EXCLUSIVAMENTE um objeto JSON valido com as chaves: "
        '"headline", "summary", "selected_experiences" (lista de {"source_index", "technologies", '
        '"bullets"}) e "highlighted_skills".'
    )

    title_note = (
        f"Titulo/senioridade atual precisa aproximar-se de '{job_title}' mantendo veracidade."
        if current_breakdown.title_match_score < 75.0
        else "Alinhamento de titulo/cargo adequado; preserve clareza para ATS."
    )
    structure_note = (
        "Inclua verbos de acao fortes e utilize as metricas reais ja comprovadas no Perfil Mestre."
        if current_breakdown.structure_score < 85.0
        else "Estrutura ja solida; mantenha bullets objetivos orientados a resultado."
    )

    diagnostics = {
        "ats_score_atual": current_score,
        "pilares_atuais": current_breakdown.model_dump(),
        "skills_comprovadas_ainda_pouco_destacadas": underhighlighted_skills,
        "palavras_chave_dominio_comprovadas": proven_domain_keywords,
        "metricas_reais_do_perfil_mestre": factual_metrics,
        "diagnostico_titulo": title_note,
        "diagnostico_estrutura": structure_note,
        "lacunas_reais_proibidas": true_missing_skills,
    }

    current_snapshot_block = ""
    if request.preserve_manual_edits:
        current_snapshot = {
            "headline": current_content.headline,
            "summary": current_content.summary,
            "selected_experiences": _map_experiences_to_source_indices(
                current_content.experiences, profile
            ),
            "highlighted_skills": current_content.highlighted_skills,
        }
        current_snapshot_block = (
            "\n=== VERSAO ATUAL NO EDITOR (PRESERVAR AJUSTES MANUAIS FACTUAIS) ===\n"
            f"{json.dumps(current_snapshot, ensure_ascii=False)}\n"
        )

    focus_block = (
        f"\nInstrucoes prioritarias do candidato: {request.focus_instructions}\n"
        if request.focus_instructions
        else ""
    )

    user_prompt = (
        f"Idioma de saida do curriculo: {lang_instruction}.\n"
        f"Objetivo: elevar os 4 pilares do Score ATS utilizando EXCLUSIVAMENTE fatos reais "
        f"do Perfil Mestre.\n\n"
        f"=== VAGA ALVO ===\n"
        f"Empresa: {company_name}\n"
        f"Cargo: {job_title}\n"
        f"Descricao da vaga:\n{job_description[:5000]}\n\n"
        f"=== DIAGNOSTICO ATS E OPORTUNIDADES FACTUAIS ===\n"
        f"{json.dumps(diagnostics, ensure_ascii=False)}\n"
        f"{current_snapshot_block}"
        f"\n=== PERFIL MESTRE CANONICO (FONTE UNICA DA VERDADE) ===\n"
        f"{json.dumps(_build_profile_facts(profile), ensure_ascii=False)}\n"
        f"{focus_block}\n"
        "Otimize headline, summary, selected_experiences (via source_index) e highlighted_skills "
        "incorporando as skills comprovadas pouco destacadas e termos de dominio reais "
        "sem inventar nenhum dado ausente do Perfil Mestre."
    )
    return system_prompt, user_prompt


def _sanitize_supporting_text(
    raw_text: Any,
    *,
    field_label: str,
    factual_canonical: set[str],
    factual_metrics: set[str],
    warnings: list[str],
) -> str | None:
    """Remove sentencas com skills ou metricas nao comprovadas em textos de apoio."""
    text = str(raw_text or "").strip()
    if not text:
        return None
    safe_sentences: list[str] = []
    for sentence in _SENTENCE_SPLIT_RE.split(text):
        sent = sentence.strip()
        if not sent:
            continue
        bad_skills = _text_contains_unverified_skills(sent, factual_canonical)
        bad_metrics = _text_contains_unverified_metrics(sent, factual_metrics)
        if bad_skills:
            warnings.append(
                f"Removida mencao nao comprovada em {field_label}: {', '.join(bad_skills)}."
            )
            continue
        if bad_metrics:
            warnings.append(
                f"Removida metrica ausente do Perfil Mestre em {field_label}: "
                f"{', '.join(bad_metrics)}."
            )
            continue
        safe_sentences.append(sent)
    return " ".join(safe_sentences).strip() or None


def _enforce_factual_grounding(
    *,
    llm_payload: dict[str, Any],
    profile: MasterProfile,
    missing_skills: list[str],
    target_language: Literal["pt-BR", "en"] = "pt-BR",
    template_style: ResumeTemplateStyle = "classic",
) -> TailoredContentSchema:
    """Valida e higieniza deterministicamente o JSON da LLM contra o MasterProfile."""
    warnings: list[str] = []
    factual_canonical = collect_profile_skills(profile)
    factual_raw_tokens = _extract_profile_raw_skill_tokens(profile)
    factual_metrics = _extract_profile_metric_tokens(profile)

    # 1. Headline & Summary (remove sentencas com skills ou metricas inventadas)
    headline = str(llm_payload.get("headline") or profile.target_role or "").strip()[:200]
    if _text_contains_unverified_skills(headline, factual_canonical):
        headline = (profile.target_role or "").strip()[:200]
        warnings.append("Headline ajustada para o cargo alvo do Perfil Mestre por seguranca.")

    raw_summary = str(llm_payload.get("summary") or profile.base_summary or "").strip()
    safe_sentences: list[str] = []
    for sentence in _SENTENCE_SPLIT_RE.split(raw_summary):
        sent = sentence.strip()
        if not sent:
            continue
        bad_skills = _text_contains_unverified_skills(sent, factual_canonical)
        bad_metrics = _text_contains_unverified_metrics(sent, factual_metrics)
        if bad_skills:
            warnings.append(f"Removida mencao nao comprovada no resumo: {', '.join(bad_skills)}.")
            continue
        if bad_metrics:
            warnings.append(
                f"Removida metrica numerica ausente no Perfil Mestre: {', '.join(bad_metrics)}."
            )
            continue
        safe_sentences.append(sent)

    summary = " ".join(safe_sentences).strip() or (profile.base_summary or "").strip()

    # 2. Experiencias estritamente ancoradas nos registros canonicos
    canonical_exps = [
        ExperienceItem.model_validate(exp)
        for exp in (profile.experiences or [])
        if isinstance(exp, dict)
    ]
    llm_exps = llm_payload.get("selected_experiences") or []
    anchored_experiences: list[ExperienceItem] = []
    used_indices: set[int] = set()

    if isinstance(llm_exps, list):
        for item in llm_exps:
            if not isinstance(item, dict):
                continue
            src_idx = item.get("source_index")
            matched_idx: int | None = None
            if (
                isinstance(src_idx, int)
                and not isinstance(src_idx, bool)
                and 0 <= src_idx < len(canonical_exps)
            ):
                matched_idx = src_idx
            else:
                comp_norm = strip_accents_lower(str(item.get("company") or ""))
                role_norm = strip_accents_lower(str(item.get("role") or ""))
                for idx, canon in enumerate(canonical_exps):
                    if strip_accents_lower(canon.company) == comp_norm and (
                        not role_norm or strip_accents_lower(canon.role) == role_norm
                    ):
                        matched_idx = idx
                        break

            if matched_idx is None:
                fake_company = str(item.get("company") or "Desconhecida")
                warnings.append(
                    f"Experiencia '{fake_company}' descartada por nao constar no Perfil Mestre."
                )
                continue
            if matched_idx in used_indices:
                continue
            used_indices.add(matched_idx)

            canon = canonical_exps[matched_idx]
            proposed_techs = [
                str(t).strip()
                for t in (item.get("technologies") or [])
                if str(t).strip()
                and _is_skill_token_factual(str(t).strip(), factual_raw_tokens, factual_canonical)
            ]
            if not proposed_techs:
                proposed_techs = list(canon.technologies)

            safe_bullets: list[str] = []
            for raw_b in item.get("bullets") or []:
                bullet = str(raw_b).strip()
                if not bullet:
                    continue
                bad_b_skills = _text_contains_unverified_skills(bullet, factual_canonical)
                bad_b_metrics = _text_contains_unverified_metrics(bullet, factual_metrics)
                if bad_b_skills or bad_b_metrics:
                    warnings.append(
                        f"Bullet ajustado revertido para texto original de '{canon.company}' "
                        "por conter termo ou metrica nao comprovada."
                    )
                    continue
                safe_bullets.append(bullet)

            if not safe_bullets:
                safe_bullets = list(canon.bullets)

            anchored_experiences.append(
                ExperienceItem(
                    company=canon.company,
                    role=canon.role,
                    start_date=canon.start_date,
                    end_date=canon.end_date,
                    is_current=canon.is_current,
                    location=canon.location,
                    technologies=proposed_techs,
                    bullets=safe_bullets,
                )
            )

    if not anchored_experiences:
        anchored_experiences = list(canonical_exps)

    # 3. Skills destacadas (somente factuais)
    raw_highlighted = [str(s).strip() for s in (llm_payload.get("highlighted_skills") or [])]
    highlighted_skills: list[str] = []
    seen_hl: set[str] = set()
    for s in raw_highlighted:
        if not s:
            continue
        norm = strip_accents_lower(s)
        is_factual = _is_skill_token_factual(s, factual_raw_tokens, factual_canonical)
        if is_factual and norm not in seen_hl:
            seen_hl.add(norm)
            highlighted_skills.append(s)
        elif not is_factual:
            warnings.append(f"Skill destacada nao comprovada removida: {s}.")

    # 4. Education, Skills canonicas, Projects e Certifications sempre do Perfil Mestre
    canonical_skills = SkillsGroup.model_validate(profile.skills or {})
    canonical_education = [
        EducationItem.model_validate(e) for e in (profile.education or []) if isinstance(e, dict)
    ]
    canonical_projects = [
        ProjectItem.model_validate(p) for p in (profile.projects or []) if isinstance(p, dict)
    ]
    canonical_certs = [
        CertificationItem.model_validate(c)
        for c in (profile.certifications or [])
        if isinstance(c, dict)
    ]

    return TailoredContentSchema(
        full_name=profile.full_name,
        email=profile.email,
        phone=profile.phone,
        location=profile.location,
        linkedin_url=profile.linkedin_url,
        github_url=profile.github_url,
        portfolio_url=profile.portfolio_url,
        headline=headline,
        summary=summary,
        experiences=anchored_experiences,
        education=canonical_education,
        skills=canonical_skills,
        projects=canonical_projects,
        certifications=canonical_certs,
        highlighted_skills=highlighted_skills,
        missing_skills_acknowledged=list(missing_skills),
        anti_hallucination_warnings=list(dict.fromkeys(warnings)),
        target_language=target_language,
        template_style=template_style,
    )


def _sanitize_supporting_fields(
    *,
    llm_payload: dict[str, Any],
    profile: MasterProfile,
    warnings: list[str],
) -> tuple[str | None, str | None, list[str]]:
    """Higieniza recruiter_pitch e why_company_answer contra fatos do Perfil Mestre."""
    factual_canonical = collect_profile_skills(profile)
    factual_metrics = _extract_profile_metric_tokens(profile)
    updated_warnings = list(warnings)
    recruiter_pitch = _sanitize_supporting_text(
        llm_payload.get("recruiter_pitch"),
        field_label="recruiter_pitch",
        factual_canonical=factual_canonical,
        factual_metrics=factual_metrics,
        warnings=updated_warnings,
    )
    why_company = _sanitize_supporting_text(
        llm_payload.get("why_company_answer"),
        field_label="why_company_answer",
        factual_canonical=factual_canonical,
        factual_metrics=factual_metrics,
        warnings=updated_warnings,
    )
    return recruiter_pitch, why_company, list(dict.fromkeys(updated_warnings))


def evaluate_tailored_content_ats(
    *,
    content: TailoredContentSchema,
    job_title: str,
    job_description: str,
    preextracted_keywords: dict[str, Any] | None = None,
) -> tuple[int, list[str], list[str], TailoredAtsBreakdown]:
    """Calcula Score ATS deterministico e 4 pilares usando snapshot completo do conteudo."""
    skills_payload: dict[str, list[str]] = {
        key: list(values) if isinstance(values, list) else []
        for key, values in content.skills.model_dump().items()
    }
    existing_norms = {
        strip_accents_lower(str(item))
        for values in skills_payload.values()
        for item in values
        if str(item).strip()
    }
    extra_highlighted: list[str] = []
    for raw_skill in content.highlighted_skills:
        cleaned = str(raw_skill).strip()
        norm = strip_accents_lower(cleaned)
        if cleaned and norm not in existing_norms:
            existing_norms.add(norm)
            extra_highlighted.append(cleaned)
    if extra_highlighted:
        skills_payload["highlighted"] = extra_highlighted

    transient_profile = MasterProfile(
        id=uuid.uuid4(),
        profile_name="Adaptado",
        target_role=content.headline,
        is_default=False,
        full_name=content.full_name,
        email=content.email,
        phone=content.phone,
        location=content.location,
        base_summary=content.summary,
        experiences=[exp.model_dump() for exp in content.experiences],
        education=[edu.model_dump() for edu in content.education],
        skills=skills_payload,
        projects=[proj.model_dump() for proj in content.projects],
        certifications=[cert.model_dump() for cert in content.certifications],
    )
    score, breakdown, _ = score_job_against_profile(
        title=job_title,
        description_raw=job_description,
        profile=transient_profile,
        preextracted_keywords=preextracted_keywords,
    )
    ats_breakdown = TailoredAtsBreakdown(
        hard_skills_score=max(0.0, min(100.0, float(breakdown.get("hard_skills_score") or 0.0))),
        title_match_score=max(0.0, min(100.0, float(breakdown.get("title_match_score") or 0.0))),
        domain_keywords_score=max(
            0.0, min(100.0, float(breakdown.get("domain_keywords_score") or 0.0))
        ),
        structure_score=max(0.0, min(100.0, float(breakdown.get("structure_score") or 0.0))),
        recommendations=list(breakdown.get("recommendations") or []),
    )
    return (
        score,
        list(breakdown.get("matched_skills") or []),
        list(breakdown.get("missing_skills") or []),
        ats_breakdown,
    )


async def _resolve_tailoring_context(
    session: AsyncSession,
    *,
    job_posting_id: uuid.UUID | None,
    application_id: uuid.UUID | None,
) -> tuple[Application, JobPosting | None, str, str, str]:
    job: JobPosting | None = None
    application: Application | None = None

    if job_posting_id is not None:
        job = await session.get(JobPosting, job_posting_id)
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vaga informada nao encontrada.",
            )

    if application_id is not None:
        application = await session.get(Application, application_id)
        if application is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Candidatura informada nao encontrada.",
            )
        if job is None and application.job_posting_id is not None:
            job = await session.get(JobPosting, application.job_posting_id)

    if application is None and job is not None:
        existing_app = (
            await session.execute(
                select(Application)
                .where(Application.job_posting_id == job.id)
                .order_by(Application.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        if existing_app is not None:
            application = existing_app
            if application.status == ApplicationStatus.SAVED:
                append_status_transition(
                    application,
                    to_status=ApplicationStatus.TAILORING,
                    source="studio",
                    note="Curriculo adaptado iniciado no Estudio.",
                    from_status_override=ApplicationStatus.SAVED,
                )
        else:
            pos_stmt = select(func.coalesce(func.max(Application.board_position), -1)).where(
                Application.status == ApplicationStatus.TAILORING
            )
            next_pos = int((await session.execute(pos_stmt)).scalar_one()) + 1
            now = utc_now()
            application = Application(
                job_posting_id=job.id,
                company_name=job.company_name,
                role_title=job.title,
                job_url=job.url,
                platform=job.source.value,
                status=ApplicationStatus.TAILORING,
                board_position=next_pos,
                created_at=now,
                last_status_change_at=now,
                status_history=[],
            )
            append_status_transition(
                application,
                to_status=ApplicationStatus.TAILORING,
                source="studio",
                note="Card criado automaticamente ao adaptar curriculo no Estudio.",
                changed_at=now,
                from_status_override=None,
            )
            session.add(application)
            await session.flush()

    assert application is not None
    company_name = job.company_name if job is not None else application.company_name
    job_title = job.title if job is not None else application.role_title
    job_description = (
        job.description_raw
        if job is not None
        else (application.notes or f"{application.role_title} - {application.company_name}")
    )
    return application, job, company_name, job_title, job_description


def _extract_job_context(
    job: JobPosting | None,
    application: Application | None,
) -> tuple[str, str, str, dict[str, Any] | None]:
    company_name = (
        job.company_name
        if job is not None
        else (application.company_name if application is not None else "empresa")
    )
    role_title = (
        job.title
        if job is not None
        else (application.role_title if application is not None else "")
    )
    app_notes = application.notes if application is not None else None
    job_desc = (
        job.description_raw
        if job is not None
        else (app_notes or f"{role_title} - {company_name}".strip(" -"))
    )
    keywords = dict(job.extracted_keywords or {}) if job is not None else None
    return company_name, role_title, job_desc, keywords


async def _load_resume_relations(
    session: AsyncSession,
    entity: TailoredResume,
) -> tuple[Application | None, JobPosting | None, MasterProfile | None]:
    application = await session.get(Application, entity.application_id)
    job = await session.get(JobPosting, entity.job_posting_id) if entity.job_posting_id else None
    profile = (
        await session.get(MasterProfile, entity.master_profile_id)
        if entity.master_profile_id
        else None
    )
    return application, job, profile


async def _to_tailored_read(
    session: AsyncSession,
    entity: TailoredResume,
    *,
    application: Application | None = None,
    job: JobPosting | None = None,
    profile: MasterProfile | None = None,
    matched_after: list[str] | None = None,
    missing_after: list[str] | None = None,
    ats_breakdown_after: TailoredAtsBreakdown | None = None,
    html_preview: str | None = None,
) -> TailoredResumeRead:
    content = TailoredContentSchema.model_validate(entity.tailored_content)
    if application is None:
        application = await session.get(Application, entity.application_id)
    if job is None and entity.job_posting_id:
        job = await session.get(JobPosting, entity.job_posting_id)
    if profile is None and entity.master_profile_id:
        profile = await session.get(MasterProfile, entity.master_profile_id)

    company_name = (
        job.company_name
        if job is not None
        else (application.company_name if application is not None else "")
    )
    role_title = (
        job.title
        if job is not None
        else (application.role_title if application is not None else "")
    )
    app_notes = application.notes if application is not None else None
    job_desc = job.description_raw if job is not None else (app_notes or role_title)
    keywords = dict(job.extracted_keywords or {}) if job is not None else None

    if matched_after is None or missing_after is None or ats_breakdown_after is None:
        _, matched_after, missing_after, ats_breakdown_after = evaluate_tailored_content_ats(
            content=content,
            job_title=role_title,
            job_description=job_desc,
            preextracted_keywords=keywords,
        )
    if html_preview is None:
        html_preview = render_tailored_resume_html(content, target_language=content.target_language)

    return TailoredResumeRead(
        id=entity.id,
        master_profile_id=entity.master_profile_id,
        application_id=entity.application_id,
        job_posting_id=entity.job_posting_id,
        ats_score_before=entity.ats_score_before,
        ats_score_after=entity.ats_score_after,
        tailored_content=content,
        recruiter_pitch=entity.recruiter_pitch,
        why_company_answer=entity.why_company_answer,
        pdf_path=entity.pdf_path,
        docx_path=entity.docx_path,
        llm_provider_used=entity.llm_provider_used,
        created_at=entity.created_at,
        company_name=company_name,
        role_title=role_title,
        profile_name=profile.profile_name if profile is not None else None,
        matched_skills_after=matched_after,
        missing_skills_after=missing_after,
        ats_breakdown_after=ats_breakdown_after,
        can_restore_ai_version=entity.initial_tailored_content is not None,
        html_preview=html_preview,
    )


async def _persist_tailored_changes(
    session: AsyncSession,
    entity: TailoredResume,
    content: TailoredContentSchema,
    *,
    application: Application | None,
    job: JobPosting | None,
    profile: MasterProfile | None,
    regenerate_files: bool = True,
) -> TailoredResumeRead:
    """Recalcula ATS, re-exporta arquivos via thread pool, commita e retorna leitura completa."""
    company_name, role_title, job_desc, keywords = _extract_job_context(job, application)
    score_after, matched_after, missing_after, ats_breakdown_after = evaluate_tailored_content_ats(
        content=content,
        job_title=role_title,
        job_description=job_desc,
        preextracted_keywords=keywords,
    )
    entity.tailored_content = content.model_dump()
    entity.ats_score_after = score_after

    html_preview: str | None = None
    if regenerate_files:
        pdf_path, docx_path, html_preview = await asyncio.to_thread(
            export_tailored_resume_files,
            resume_id=entity.id,
            company_name=company_name,
            content=content,
            target_language=content.target_language,
        )
        entity.pdf_path = pdf_path
        entity.docx_path = docx_path

    await session.commit()
    await session.refresh(entity)
    return await _to_tailored_read(
        session,
        entity,
        application=application,
        job=job,
        profile=profile,
        matched_after=matched_after,
        missing_after=missing_after,
        ats_breakdown_after=ats_breakdown_after,
        html_preview=html_preview,
    )


async def generate_tailored_resume(
    session: AsyncSession,
    payload: TailorGenerateRequest,
    *,
    llm_transport: httpx.AsyncBaseTransport | None = None,
) -> TailoredResumeRead:
    """Orquestra adaptacao anti-alucinacao via LLM gratuito e exporta PDF/DOCX ATS-clean."""
    profile = await resolve_target_profile(session, payload.master_profile_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cadastre ao menos um Perfil Mestre antes de adaptar o curriculo.",
        )

    application, job, company_name, job_title, job_description = await _resolve_tailoring_context(
        session,
        job_posting_id=payload.job_posting_id,
        application_id=payload.application_id,
    )

    keywords = (
        dict(job.extracted_keywords or {})
        if job is not None and job.extracted_keywords
        else extract_job_keywords(job_title, job_description)
    )
    score_before, breakdown_before, _ = score_job_against_profile(
        title=job_title,
        description_raw=job_description,
        profile=profile,
        preextracted_keywords=keywords,
    )
    matched_before = list(breakdown_before.get("matched_skills") or [])
    missing_before = list(breakdown_before.get("missing_skills") or [])

    sys_prompt, usr_prompt = _build_prompts(
        profile=profile,
        job_title=job_title,
        company_name=company_name,
        job_description=job_description,
        matched_skills=matched_before,
        missing_skills=missing_before,
        request=payload,
    )

    try:
        llm_res = await generate_structured_json(
            system_prompt=sys_prompt,
            user_prompt=usr_prompt,
            transport=llm_transport,
        )
    except LLMRouterError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    tailored_content = _enforce_factual_grounding(
        llm_payload=llm_res.payload,
        profile=profile,
        missing_skills=missing_before,
        target_language=payload.target_language,
        template_style=payload.template_style,
    )

    recruiter_pitch, why_company, updated_warnings = _sanitize_supporting_fields(
        llm_payload=llm_res.payload,
        profile=profile,
        warnings=tailored_content.anti_hallucination_warnings,
    )
    if len(updated_warnings) != len(tailored_content.anti_hallucination_warnings):
        tailored_content = tailored_content.model_copy(
            update={"anti_hallucination_warnings": updated_warnings}
        )

    score_after, matched_after, missing_after, ats_breakdown_after = evaluate_tailored_content_ats(
        content=tailored_content,
        job_title=job_title,
        job_description=job_description,
        preextracted_keywords=keywords,
    )

    resume_id = uuid.uuid4()
    pdf_path, docx_path, html_preview = await asyncio.to_thread(
        export_tailored_resume_files,
        resume_id=resume_id,
        company_name=company_name,
        content=tailored_content,
        target_language=payload.target_language,
    )

    if application.master_profile_id is None:
        application.master_profile_id = profile.id

    entity = TailoredResume(
        id=resume_id,
        master_profile_id=profile.id,
        application_id=application.id,
        job_posting_id=job.id if job is not None else None,
        ats_score_before=score_before,
        ats_score_after=score_after,
        tailored_content=tailored_content.model_dump(),
        initial_tailored_content=tailored_content.model_dump(),
        recruiter_pitch=recruiter_pitch,
        why_company_answer=why_company,
        pdf_path=pdf_path,
        docx_path=docx_path,
        llm_provider_used=llm_res.provider_used,
        created_at=utc_now(),
    )
    session.add(entity)
    await session.commit()
    await session.refresh(entity)

    return await _to_tailored_read(
        session,
        entity,
        application=application,
        job=job,
        profile=profile,
        matched_after=matched_after,
        missing_after=missing_after,
        ats_breakdown_after=ats_breakdown_after,
        html_preview=html_preview,
    )


async def list_tailored_resumes(
    session: AsyncSession,
    *,
    job_posting_id: uuid.UUID | None = None,
    application_id: uuid.UUID | None = None,
    limit: int = 20,
) -> list[TailoredResumeRead]:
    """Lista versoes adaptadas de curriculos ordenadas da mais recente."""
    stmt = select(TailoredResume).order_by(TailoredResume.created_at.desc()).limit(limit)
    if job_posting_id is not None:
        stmt = stmt.where(TailoredResume.job_posting_id == job_posting_id)
    if application_id is not None:
        stmt = stmt.where(TailoredResume.application_id == application_id)

    rows = list((await session.execute(stmt)).scalars().all())
    if not rows:
        return []

    app_ids = {row.application_id for row in rows}
    job_ids = {row.job_posting_id for row in rows if row.job_posting_id is not None}
    profile_ids = {row.master_profile_id for row in rows if row.master_profile_id is not None}

    apps_by_id = {
        app.id: app
        for app in (
            await session.execute(select(Application).where(Application.id.in_(app_ids)))
        )
        .scalars()
        .all()
    }
    jobs_by_id = (
        {
            job.id: job
            for job in (
                await session.execute(select(JobPosting).where(JobPosting.id.in_(job_ids)))
            )
            .scalars()
            .all()
        }
        if job_ids
        else {}
    )
    profiles_by_id = (
        {
            prof.id: prof
            for prof in (
                await session.execute(
                    select(MasterProfile).where(MasterProfile.id.in_(profile_ids))
                )
            )
            .scalars()
            .all()
        }
        if profile_ids
        else {}
    )

    return [
        await _to_tailored_read(
            session,
            row,
            application=apps_by_id.get(row.application_id),
            job=jobs_by_id.get(row.job_posting_id) if row.job_posting_id else None,
            profile=profiles_by_id.get(row.master_profile_id) if row.master_profile_id else None,
        )
        for row in rows
    ]


async def get_tailored_resume_entity_or_404(
    session: AsyncSession,
    resume_id: uuid.UUID,
) -> TailoredResume:
    """Busca TailoredResume ou levanta HTTP 404 em PT-BR."""
    entity = await session.get(TailoredResume, resume_id)
    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Curriculo adaptado nao encontrado.",
        )
    return entity


async def get_tailored_resume_detail(
    session: AsyncSession,
    resume_id: uuid.UUID,
) -> TailoredResumeRead:
    """Retorna detalhe completo de um curriculo adaptado."""
    entity = await get_tailored_resume_entity_or_404(session, resume_id)
    return await _to_tailored_read(session, entity)


async def update_tailored_resume(
    session: AsyncSession,
    resume_id: uuid.UUID,
    payload: TailoredResumeUpdate,
) -> TailoredResumeRead:
    """Permite edicao manual no Estudio, recalcula Score ATS e regenera PDF/DOCX."""
    entity = await get_tailored_resume_entity_or_404(session, resume_id)

    prev_content = entity.tailored_content or {}
    prev_lang = prev_content.get("target_language", "pt-BR")
    prev_style = prev_content.get("template_style", "classic")
    if payload.tailored_content is not None:
        updated_data = payload.tailored_content.model_dump()
        if (
            "target_language" not in payload.tailored_content.model_fields_set
            and prev_lang in {"pt-BR", "en"}
        ):
            updated_data["target_language"] = prev_lang
        if (
            "template_style" not in payload.tailored_content.model_fields_set
            and prev_style in {"classic", "compact", "modern"}
        ):
            updated_data["template_style"] = prev_style
        entity.tailored_content = updated_data
    if payload.recruiter_pitch is not None:
        entity.recruiter_pitch = payload.recruiter_pitch
    if payload.why_company_answer is not None:
        entity.why_company_answer = payload.why_company_answer

    application, job, profile = await _load_resume_relations(session, entity)
    content = TailoredContentSchema.model_validate(entity.tailored_content)
    return await _persist_tailored_changes(
        session,
        entity,
        content,
        application=application,
        job=job,
        profile=profile,
        regenerate_files=payload.regenerate_files or payload.tailored_content is not None,
    )


async def optimize_tailored_resume_ats(
    session: AsyncSession,
    resume_id: uuid.UUID,
    payload: TailorOptimizeAtsRequest,
    *,
    llm_transport: httpx.AsyncBaseTransport | None = None,
) -> TailoredResumeRead:
    """Reotimiza os 4 pilares ATS com 100% factualidade ancorada no Perfil Mestre."""
    entity = await get_tailored_resume_entity_or_404(session, resume_id)
    application, job, profile = await _load_resume_relations(session, entity)
    if profile is None and application is not None and application.master_profile_id is not None:
        profile = await session.get(MasterProfile, application.master_profile_id)
    if profile is None:
        profile = await resolve_target_profile(session, None)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cadastre ou vincule um Perfil Mestre antes de otimizar o curriculo.",
        )

    company_name, role_title, job_desc, keywords = _extract_job_context(job, application)
    effective_keywords = keywords if keywords else extract_job_keywords(role_title, job_desc)
    current_content = TailoredContentSchema.model_validate(entity.tailored_content)

    current_score, current_matched, _, current_breakdown = evaluate_tailored_content_ats(
        content=current_content,
        job_title=role_title,
        job_description=job_desc,
        preextracted_keywords=effective_keywords,
    )
    _, profile_breakdown, _ = score_job_against_profile(
        title=role_title,
        description_raw=job_desc,
        profile=profile,
        preextracted_keywords=effective_keywords,
    )
    profile_matched = list(profile_breakdown.get("matched_skills") or [])
    profile_missing = list(profile_breakdown.get("missing_skills") or [])

    current_matched_norms = {strip_accents_lower(s) for s in current_matched}
    current_hl_norms = {strip_accents_lower(s) for s in current_content.highlighted_skills}
    underhighlighted_skills = [
        skill
        for skill in profile_matched
        if strip_accents_lower(skill) not in current_matched_norms
        or strip_accents_lower(skill) not in current_hl_norms
    ]

    profile_ctx = build_profile_scoring_context(profile)
    job_domains = list(effective_keywords.get("domain_keywords") or [])
    proven_domain_keywords = [d for d in job_domains if d in profile_ctx.matched_domains]
    factual_metrics = sorted(_extract_profile_metric_tokens(profile))

    sys_prompt, usr_prompt = _build_optimize_prompts(
        profile=profile,
        current_content=current_content,
        job_title=role_title,
        company_name=company_name,
        job_description=job_desc,
        current_score=current_score,
        current_breakdown=current_breakdown,
        underhighlighted_skills=underhighlighted_skills,
        proven_domain_keywords=proven_domain_keywords,
        true_missing_skills=profile_missing,
        factual_metrics=factual_metrics,
        request=payload,
    )

    try:
        llm_res = await generate_structured_json(
            system_prompt=sys_prompt,
            user_prompt=usr_prompt,
            transport=llm_transport,
        )
    except LLMRouterError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    optimized_content = _enforce_factual_grounding(
        llm_payload=llm_res.payload,
        profile=profile,
        missing_skills=profile_missing,
        target_language=current_content.target_language,
        template_style=current_content.template_style,
    )

    if (
        ("recruiter_pitch" in llm_res.payload and llm_res.payload.get("recruiter_pitch"))
        or ("why_company_answer" in llm_res.payload and llm_res.payload.get("why_company_answer"))
    ):
        pitch, why_company, updated_warnings = _sanitize_supporting_fields(
            llm_payload=llm_res.payload,
            profile=profile,
            warnings=optimized_content.anti_hallucination_warnings,
        )
        if pitch is not None and (not payload.preserve_manual_edits or not entity.recruiter_pitch):
            entity.recruiter_pitch = pitch
        if why_company is not None and (
            not payload.preserve_manual_edits or not entity.why_company_answer
        ):
            entity.why_company_answer = why_company
        if len(updated_warnings) != len(optimized_content.anti_hallucination_warnings):
            optimized_content = optimized_content.model_copy(
                update={"anti_hallucination_warnings": updated_warnings}
            )

    entity.llm_provider_used = llm_res.provider_used
    return await _persist_tailored_changes(
        session,
        entity,
        optimized_content,
        application=application,
        job=job,
        profile=profile,
        regenerate_files=True,
    )


async def promote_skill_to_tailored_resume(
    session: AsyncSession,
    resume_id: uuid.UUID,
    payload: TailorPromoteSkillRequest,
) -> TailoredResumeRead:
    """Adiciona competencia confirmada pelo candidato ao curriculo e opcionalmente ao Perfil."""
    if payload.confirmed_real_experience is not True:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Confirme que voce possui experiencia real nesta competencia "
                "antes de inclui-la."
            ),
        )

    skill_clean = payload.skill.strip()
    if not skill_clean:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Informe o nome da competencia para adicionar ao curriculo.",
        )

    entity = await get_tailored_resume_entity_or_404(session, resume_id)
    application, job, profile = await _load_resume_relations(session, entity)
    content = TailoredContentSchema.model_validate(entity.tailored_content)

    skill_key = skill_clean.casefold()
    highlighted = list(content.highlighted_skills)
    if not any(item.strip().casefold() == skill_key for item in highlighted):
        highlighted.append(skill_clean)
    content.highlighted_skills = highlighted

    skills_dump = content.skills.model_dump()
    bucket = list(skills_dump.get(payload.category) or [])
    if not any(str(item).strip().casefold() == skill_key for item in bucket):
        bucket.append(skill_clean)
    skills_dump[payload.category] = bucket
    content.skills = SkillsGroup.model_validate(skills_dump)

    promoted_canon = {item.casefold() for item in extract_canonical_skills(skill_clean)}
    content.missing_skills_acknowledged = [
        item
        for item in content.missing_skills_acknowledged
        if item.strip().casefold() != skill_key and item.strip().casefold() not in promoted_canon
    ]

    if (
        payload.sync_to_master_profile
        and entity.master_profile_id is not None
        and profile is not None
    ):
        master_skills: dict[str, list[str]] = {
            key: list(values) if isinstance(values, list) else []
            for key, values in (profile.skills or {}).items()
        }
        master_bucket = list(master_skills.get(payload.category) or [])
        if not any(str(item).strip().casefold() == skill_key for item in master_bucket):
            master_bucket.append(skill_clean)
        master_skills[payload.category] = master_bucket
        profile.skills = master_skills

    return await _persist_tailored_changes(
        session,
        entity,
        content,
        application=application,
        job=job,
        profile=profile,
        regenerate_files=True,
    )


async def restore_ai_version(
    session: AsyncSession,
    resume_id: uuid.UUID,
) -> TailoredResumeRead:
    """Restaura a versao original gerada pela IA mantendo o snapshot preservado."""
    entity = await get_tailored_resume_entity_or_404(session, resume_id)
    if entity.initial_tailored_content is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Nao ha versao original da IA disponivel para restaurar neste curriculo.",
        )

    restored_payload = copy.deepcopy(entity.initial_tailored_content)
    content = TailoredContentSchema.model_validate(restored_payload)
    application, job, profile = await _load_resume_relations(session, entity)
    return await _persist_tailored_changes(
        session,
        entity,
        content,
        application=application,
        job=job,
        profile=profile,
        regenerate_files=True,
    )
