"""Schemas Pydantic v2 para sincronizacao IMAP somente leitura e eventos de e-mail."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ApplicationStatus


class ImapTestRequest(BaseModel):
    """Parametros opcionais para testar conexao IMAP antes de salvar no .env."""

    model_config = ConfigDict(str_strip_whitespace=True)

    imap_host: str | None = Field(default=None, max_length=255)
    imap_port: int | None = Field(default=None, ge=1, le=65535)
    imap_user: str | None = Field(default=None, max_length=255)
    imap_app_password: str | None = Field(default=None, max_length=255)


class EmailTestConnectionResponse(BaseModel):
    """Resultado estruturado do teste de conexao IMAP em modo readonly=True."""

    ok: bool
    host: str
    port: int
    readonly_verified: bool = False
    inbox_message_count: int | None = None
    message: str


class EmailSyncRequest(BaseModel):
    """Parametros para disparo manual da sincronizacao IMAP somente leitura."""

    lookback_days: int | None = Field(default=None, ge=1, le=180)
    max_messages: int = Field(default=40, ge=1, le=200)


class EmailSyncReport(BaseModel):
    """Relatorio resumido de uma execucao de rastreamento de e-mails."""

    started_at: datetime
    finished_at: datetime
    scanned_messages: int = 0
    already_processed_skipped: int = 0
    privacy_filtered_skipped: int = 0
    classified_count: int = 0
    applications_updated: int = 0
    applications_created: int = 0
    llm_failures: int = 0
    warnings: list[str] = Field(default_factory=list)


class EmailEventListItem(BaseModel):
    """Evento recente de e-mail enriquecido com dados da candidatura para a UI."""

    id: uuid.UUID
    application_id: uuid.UUID
    company_name: str
    role_title: str
    application_status: ApplicationStatus
    message_uid: str
    sender_email: str
    sender_name: str | None = None
    subject: str
    received_at: datetime
    snippet: str
    detected_status: ApplicationStatus
    confidence_score: float
    extracted_metadata: dict[str, Any] = Field(default_factory=dict)


class ImapSyncStatusResponse(BaseModel):
    """Estado atual da configuracao e do agendador de leitura IMAP."""

    imap_enabled: bool
    imap_configured: bool
    imap_host: str
    imap_port: int
    imap_user_masked: str | None = None
    sync_interval_minutes: int
    is_running: bool
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    last_report: EmailSyncReport | None = None
