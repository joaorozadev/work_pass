"""Schemas Pydantic v2 para o Painel Kanban de candidaturas e historico de etapas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.models.enums import ApplicationStatus


def _empty_str_to_none(value: Any) -> Any:
    """Normaliza string vazia ou apenas espacos para None antes da validacao de HttpUrl."""
    if isinstance(value, str) and not value.strip():
        return None
    return value


class StatusHistoryEntry(BaseModel):
    """Registro de transicao de coluna no Kanban (manual, Radar, Estudio ou IMAP)."""

    from_status: ApplicationStatus | None = None
    to_status: ApplicationStatus
    changed_at: datetime
    source: str = Field(default="manual", max_length=32)
    note: str | None = Field(default=None, max_length=500)


class EmailEventRead(BaseModel):
    """Evento de e-mail vinculado a uma candidatura para exibicao na timeline."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    message_uid: str
    sender_email: str
    sender_name: str | None = None
    subject: str
    received_at: datetime
    snippet: str
    detected_status: ApplicationStatus
    confidence_score: float
    extracted_metadata: dict[str, Any] = Field(default_factory=dict)


class TailoredResumeSummaryRead(BaseModel):
    """Resumo leve de versoes adaptadas de curriculo para download rapido no Kanban."""

    id: uuid.UUID
    master_profile_id: uuid.UUID | None = None
    ats_score_before: int
    ats_score_after: int
    llm_provider_used: str
    has_pdf: bool = False
    has_docx: bool = False
    created_at: datetime


class ApplicationCreate(BaseModel):
    """Criacao manual de card de candidatura feita fora do Radar."""

    model_config = ConfigDict(str_strip_whitespace=True)

    company_name: str = Field(min_length=1, max_length=255)
    role_title: str = Field(min_length=1, max_length=255)
    job_url: HttpUrl | None = None
    platform: str | None = Field(default="Direto", max_length=100)
    status: ApplicationStatus = ApplicationStatus.APPLIED
    job_posting_id: uuid.UUID | None = None
    master_profile_id: uuid.UUID | None = None
    applied_at: datetime | None = None
    next_action_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("job_url", mode="before")
    @classmethod
    def normalize_empty_job_url(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ApplicationUpdate(BaseModel):
    """Atualizacao de dados, notas, prazo ou etapa de uma candidatura."""

    model_config = ConfigDict(str_strip_whitespace=True)

    company_name: str | None = Field(default=None, min_length=1, max_length=255)
    role_title: str | None = Field(default=None, min_length=1, max_length=255)
    job_url: HttpUrl | None = None
    platform: str | None = Field(default=None, max_length=100)
    status: ApplicationStatus | None = None
    master_profile_id: uuid.UUID | None = None
    applied_at: datetime | None = None
    next_action_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=5000)
    status_note: str | None = Field(default=None, max_length=500)

    @field_validator("job_url", mode="before")
    @classmethod
    def normalize_empty_job_url(cls, value: Any) -> Any:
        return _empty_str_to_none(value)


class ApplicationMoveRequest(BaseModel):
    """Requisicao de drag-and-drop para mover e reordenar card no Kanban."""

    model_config = ConfigDict(str_strip_whitespace=True)

    status: ApplicationStatus
    board_position: int = Field(default=0, ge=0)
    note: str | None = Field(default=None, max_length=500)


class InterviewQuestionItem(BaseModel):
    """Pergunta provavel de entrevista com roteiro STAR ancorado no Perfil Mestre."""

    category: Literal["tecnica", "comportamental", "projeto", "negocio"]
    question: str
    why_asked: str
    suggested_star_outline: str
    grounded_experience_ref: str | None = None


class InterviewPrepRead(BaseModel):
    """Roteiro estruturado de preparacao para entrevista por vaga."""

    generated_at: datetime
    llm_provider_used: str
    role_summary: str
    questions: list[InterviewQuestionItem] = Field(default_factory=list)
    questions_to_ask_recruiter: list[str] = Field(default_factory=list)
    gaps_preparation_tips: list[str] = Field(default_factory=list)
    anti_hallucination_warnings: list[str] = Field(default_factory=list)


class InterviewPrepGenerateRequest(BaseModel):
    """Parametros opcionais para gerar roteiro de entrevista com IA factual."""

    model_config = ConfigDict(str_strip_whitespace=True)

    master_profile_id: uuid.UUID | None = None
    focus_notes: str | None = Field(default=None, max_length=600)


class ApplicationCardRead(BaseModel):
    """Representacao compacta de um card no quadro Kanban."""

    id: uuid.UUID
    job_posting_id: uuid.UUID | None = None
    master_profile_id: uuid.UUID | None = None
    master_profile_name: str | None = None
    company_name: str
    role_title: str
    job_url: str | None = None
    platform: str | None = None
    status: ApplicationStatus
    board_position: int
    applied_at: datetime | None = None
    created_at: datetime
    last_status_change_at: datetime
    next_action_date: datetime | None = None
    notes: str | None = None

    tailored_resumes_count: int = 0
    latest_tailored_resume_id: uuid.UUID | None = None
    latest_ats_score_after: int | None = None
    job_ats_score: int | None = None
    email_events_count: int = 0
    latest_email_subject: str | None = None
    latest_email_at: datetime | None = None


class ApplicationDetailRead(ApplicationCardRead):
    """Detalhe completo do card com historico de movimentacoes, CVs e e-mails."""

    status_history: list[StatusHistoryEntry] = Field(default_factory=list)
    tailored_resumes: list[TailoredResumeSummaryRead] = Field(default_factory=list)
    email_events: list[EmailEventRead] = Field(default_factory=list)
    interview_prep: InterviewPrepRead | None = None


class KanbanBoardResponse(BaseModel):
    """Visao consolidada de todos os cards do Kanban e totais."""

    items: list[ApplicationCardRead]
    total: int
