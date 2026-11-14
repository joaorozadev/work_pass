"""Rotas REST para sincronizacao IMAP somente leitura e eventos de e-mail."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.scheduler import get_imap_sync_status, run_imap_sync_with_tracking
from app.schemas.email_tracking import (
    EmailEventListItem,
    EmailSyncReport,
    EmailSyncRequest,
    EmailTestConnectionResponse,
    ImapSyncStatusResponse,
    ImapTestRequest,
)
from app.services.imap_tracker import list_recent_email_events, test_imap_connection

router = APIRouter(prefix="/emails", tags=["Rastreamento IMAP"])
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "/status",
    response_model=ImapSyncStatusResponse,
    summary="Consulta status do sincronizador IMAP somente leitura",
)
async def get_emails_status() -> ImapSyncStatusResponse:
    """Retorna configuracao mascarada, proximo agendamento e ultimo relatorio."""
    return get_imap_sync_status()


@router.get(
    "/events",
    response_model=list[EmailEventListItem],
    summary="Lista os retornos de recrutamento mais recentes capturados via IMAP",
)
async def list_email_events(
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[EmailEventListItem]:
    """Lista e-mails classificados ordenados do mais recente ao mais antigo."""
    return await list_recent_email_events(session, limit=limit)


@router.post(
    "/test-connection",
    response_model=EmailTestConnectionResponse,
    summary="Testa login IMAP e selecao INBOX com readonly=True",
)
async def test_email_connection(
    payload: ImapTestRequest | None = None,
) -> EmailTestConnectionResponse:
    """Valida credenciais IMAP sem marcar, mover ou apagar mensagens."""
    return await test_imap_connection(payload)


@router.post(
    "/sync",
    response_model=EmailSyncReport,
    summary="Executa manualmente a sincronizacao IMAP somente leitura",
)
async def sync_emails_now(
    session: DbSession,
    payload: EmailSyncRequest | None = None,
) -> EmailSyncReport:
    """Le novos e-mails com pre-filtro local de privacidade e concilia cards no Kanban."""
    return await run_imap_sync_with_tracking(session, payload)
