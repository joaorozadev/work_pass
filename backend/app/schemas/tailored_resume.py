"""Schemas Pydantic v2 para roteamento LLM, adaptacao de curriculo e exportacao ATS."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.master_profile import (
    CertificationItem,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    SkillsGroup,
)

ResumeTemplateStyle = Literal["classic", "compact", "modern"]


class TailoredAtsBreakdown(BaseModel):
    """Detalhamento dos 4 pilares deterministicos do Score ATS apos adaptacao."""

    hard_skills_score: float = Field(default=0.0, ge=0.0, le=100.0)
    title_match_score: float = Field(default=0.0, ge=0.0, le=100.0)
    domain_keywords_score: float = Field(default=0.0, ge=0.0, le=100.0)
    structure_score: float = Field(default=0.0, ge=0.0, le=100.0)
    recommendations: list[str] = Field(default_factory=list)


class TailoredContentSchema(BaseModel):
    """Conteudo estruturado de um curriculo adaptado ancorado no Perfil Mestre."""

    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=255)
    phone: str = Field(min_length=1, max_length=60)
    location: str = Field(min_length=1, max_length=160)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)

    headline: str = Field(default="", max_length=200)
    summary: str = Field(default="", max_length=4000)
    experiences: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    skills: SkillsGroup = Field(default_factory=SkillsGroup)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)

    highlighted_skills: list[str] = Field(default_factory=list)
    missing_skills_acknowledged: list[str] = Field(default_factory=list)
    anti_hallucination_warnings: list[str] = Field(default_factory=list)
    target_language: Literal["pt-BR", "en"] = "pt-BR"
    template_style: ResumeTemplateStyle = "classic"


class TailorGenerateRequest(BaseModel):
    """Solicitacao para gerar curriculo adaptado + pitch + resposta por vaga."""

    model_config = ConfigDict(str_strip_whitespace=True)

    job_posting_id: uuid.UUID | None = None
    application_id: uuid.UUID | None = None
    master_profile_id: uuid.UUID | None = None
    target_language: Literal["pt-BR", "en"] = "pt-BR"
    tone: Literal["objetivo", "tecnico", "executivo"] = "objetivo"
    template_style: ResumeTemplateStyle = "classic"
    additional_instructions: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def require_target_context(self) -> TailorGenerateRequest:
        if self.job_posting_id is None and self.application_id is None:
            raise ValueError("Informe job_posting_id ou application_id para adaptar o curriculo.")
        return self


class TailorOptimizeAtsRequest(BaseModel):
    """Solicitacao de otimizacao factual dos 4 pilares ATS mantendo veracidade."""

    model_config = ConfigDict(str_strip_whitespace=True)

    focus_instructions: str | None = Field(default=None, max_length=600)
    preserve_manual_edits: bool = True


class TailorPromoteSkillRequest(BaseModel):
    """Promocao assistida de lacuna para competencia destacada mediante confirmacao humana."""

    model_config = ConfigDict(str_strip_whitespace=True)

    skill: str = Field(min_length=1, max_length=100)
    category: Literal[
        "languages",
        "frameworks",
        "databases",
        "devops",
        "tools",
        "soft_skills",
        "languages_spoken",
    ] = "tools"
    sync_to_master_profile: bool = True
    confirmed_real_experience: bool = False

    @model_validator(mode="after")
    def require_human_confirmation(self) -> TailorPromoteSkillRequest:
        if self.confirmed_real_experience is not True:
            raise ValueError(
                "Confirme que voce possui experiencia real nesta competencia antes de inclui-la."
            )
        return self


class TailoredResumeUpdate(BaseModel):
    """Edicao interativa no Estudio de Curriculo com recalculo ATS e re-exportacao."""

    model_config = ConfigDict(str_strip_whitespace=True)

    tailored_content: TailoredContentSchema | None = None
    recruiter_pitch: str | None = Field(default=None, max_length=4000)
    why_company_answer: str | None = Field(default=None, max_length=4000)
    regenerate_files: bool = True


class TailoredResumeRead(BaseModel):
    """Representacao completa de leitura para o Estudio de Curriculo."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    master_profile_id: uuid.UUID | None = None
    application_id: uuid.UUID
    job_posting_id: uuid.UUID | None = None
    ats_score_before: int = Field(ge=0, le=100)
    ats_score_after: int = Field(ge=0, le=100)
    tailored_content: TailoredContentSchema
    recruiter_pitch: str | None = None
    why_company_answer: str | None = None
    pdf_path: str | None = None
    docx_path: str | None = None
    llm_provider_used: str
    created_at: datetime

    company_name: str = ""
    role_title: str = ""
    profile_name: str | None = None
    matched_skills_after: list[str] = Field(default_factory=list)
    missing_skills_after: list[str] = Field(default_factory=list)
    ats_breakdown_after: TailoredAtsBreakdown = Field(default_factory=TailoredAtsBreakdown)
    can_restore_ai_version: bool = False
    html_preview: str = ""


class LLMProviderStatusItem(BaseModel):
    """Status individual de cada provedor gratuito na cadeia de fallback."""

    provider: str
    model: str
    configured: bool
    reachable: bool | None = None
    last_status: str = "nao_utilizado"
    last_used_at: datetime | None = None
    last_error: str | None = None


class LLMProvidersStatusResponse(BaseModel):
    """Visao consolidada da cadeia de modelos gratuitos e ordem ativa."""

    fallback_order: list[str]
    last_provider_used: str | None = None
    priority_mode: str = "performance"
    execution_queue: list[str] = Field(default_factory=list)
    providers: list[LLMProviderStatusItem]
