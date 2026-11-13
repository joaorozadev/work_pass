"""Schemas Pydantic v2 para vagas, Score ATS deterministico e coleta multi-fonte."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import ApplicationStatus, JobSource, WorkModel


class ExtractedKeywordsSchema(BaseModel):
    """Palavras-chave e atributos extraidos deterministicamente da vaga."""

    hard_skills: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    domain_keywords: list[str] = Field(default_factory=list)
    detected_seniority: str | None = None
    detected_work_model: WorkModel = WorkModel.UNSPECIFIED


class ATSBreakdownSchema(BaseModel):
    """Detalhamento transparente e auditavel do Score ATS deterministico."""

    profile_id: str | None = None
    profile_name: str | None = None
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    hard_skills_score: float = 0.0
    title_match_score: float = 0.0
    domain_keywords_score: float = 0.0
    structure_score: float = 0.0
    recommendations: list[str] = Field(default_factory=list)


class JobPostingRead(BaseModel):
    """Representacao completa de leitura de uma vaga no Radar."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str | None = None
    dedup_hash: str
    source: JobSource
    title: str
    company_name: str
    location: str | None = None
    work_model: WorkModel
    seniority: str | None = None
    salary_range: str | None = None
    url: str
    description_raw: str
    extracted_keywords: dict[str, Any] = Field(default_factory=dict)
    ats_score: int = Field(ge=0, le=100)
    ats_breakdown: dict[str, Any] = Field(default_factory=dict)
    is_hidden: bool = False
    scraped_at: datetime
    published_at: datetime | None = None
    is_saved_application: bool = False
    application_id: uuid.UUID | None = None


class JobListResponse(BaseModel):
    """Lista paginada de vagas com metadados de filtro e perfil avaliado."""

    items: list[JobPostingRead]
    total: int
    evaluated_profile_id: uuid.UUID | None = None
    evaluated_profile_name: str | None = None


class JobCollectRequest(BaseModel):
    """Parametros para disparo sob demanda dos coletores Brasil."""

    model_config = ConfigDict(str_strip_whitespace=True)

    search_terms: list[str] = Field(default_factory=list, max_length=6)
    sources: list[JobSource] = Field(
        default_factory=lambda: [
            JobSource.GUPY,
            JobSource.LINKEDIN,
            JobSource.INDEED,
            JobSource.PROGRAMATHOR,
            JobSource.VAGAS_COM,
            JobSource.INHIRE,
        ]
    )
    location: str = Field(default="Brazil", min_length=2, max_length=120)
    work_model: WorkModel | None = None
    results_per_source: int = Field(default=10, ge=1, le=30)
    profile_id: uuid.UUID | None = None


class SourceCollectSummary(BaseModel):
    """Resultado individual de um portal durante a coleta."""

    source: JobSource
    fetched: int = 0
    inserted: int = 0
    duplicates_skipped: int = 0
    error: str | None = None


class JobCollectReport(BaseModel):
    """Relatorio consolidado de uma execucao dos coletores."""

    started_at: datetime
    finished_at: datetime
    total_fetched: int
    total_inserted: int
    total_duplicates_skipped: int
    sources: list[SourceCollectSummary] = Field(default_factory=list)


class JobManualCaptureRequest(BaseModel):
    """Captura manual por URL publica ou texto bruto colado da vaga."""

    model_config = ConfigDict(str_strip_whitespace=True)

    url: str | None = Field(default=None, max_length=2000)
    raw_text: str | None = Field(default=None, max_length=50000)
    title: str | None = Field(default=None, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    location: str | None = Field(default=None, max_length=200)
    work_model: WorkModel | None = None
    profile_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def require_url_or_text(self) -> "JobManualCaptureRequest":
        has_url = bool(self.url and self.url.strip())
        has_text = bool(self.raw_text and self.raw_text.strip())
        if not has_url and not has_text:
            raise ValueError("Informe a URL da vaga ou cole o texto da descricao.")
        return self


class JobVisibilityUpdate(BaseModel):
    """Atualiza visibilidade de uma vaga no Radar."""

    is_hidden: bool


class JobRescoreRequest(BaseModel):
    """Solicita recálculo deterministico de Score ATS contra um Perfil Mestre."""

    profile_id: uuid.UUID | None = None


class JobRescoreResponse(BaseModel):
    """Resultado do recálculo em lote de vagas."""

    updated_count: int
    profile_id: uuid.UUID | None = None
    profile_name: str | None = None


class JobSaveApplicationResponse(BaseModel):
    """Resultado da criacao/vinculacao de card na tabela applications."""

    application_id: uuid.UUID
    job_posting_id: uuid.UUID
    status: ApplicationStatus
    already_existed: bool


class CollectorStatusResponse(BaseModel):
    """Estado atual do agendador APScheduler e da ultima coleta."""

    scheduler_enabled: bool
    interval_hours: int
    is_running: bool
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    last_report: JobCollectReport | None = None
