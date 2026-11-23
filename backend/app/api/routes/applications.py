"""Rotas REST para o Painel Kanban de candidaturas."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models.enums import ApplicationStatus
from app.schemas.application import (
    ApplicationCardRead,
    ApplicationCreate,
    ApplicationDetailRead,
    ApplicationMoveRequest,
    ApplicationUpdate,
    InterviewPrepGenerateRequest,
    InterviewPrepRead,
    KanbanBoardResponse,
)
from app.services import application_service, interview_prep_service

router = APIRouter(prefix="/applications", tags=["Painel Kanban"])
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get(
    "",
    response_model=KanbanBoardResponse,
    summary="Lista todos os cards do Painel Kanban ordenados por etapa e posicao",
)
async def list_applications(
    session: DbSession,
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    master_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    platform: Annotated[str | None, Query(max_length=100)] = None,
    has_deadline: Annotated[bool | None, Query()] = None,
    has_resume: Annotated[bool | None, Query()] = None,
) -> KanbanBoardResponse:
    """Retorna cards resumidos do Kanban com contagem de curriculos e e-mails."""
    return await application_service.list_kanban_applications(
        session,
        status_filter=status_filter,
        search=search,
        master_profile_id=master_profile_id,
        platform=platform,
        has_deadline=has_deadline,
        has_resume=has_resume,
    )


@router.get(
    "/export.csv",
    summary="Exporta candidaturas do Kanban filtradas em CSV (UTF-8 BOM)",
)
async def export_applications_csv(
    session: DbSession,
    status_filter: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    master_profile_id: Annotated[uuid.UUID | None, Query()] = None,
    platform: Annotated[str | None, Query(max_length=100)] = None,
    has_deadline: Annotated[bool | None, Query()] = None,
    has_resume: Annotated[bool | None, Query()] = None,
) -> Response:
    """Gera CSV com BOM e delimitador ';' compativel com Excel PT-BR."""
    csv_bytes = await application_service.export_applications_csv(
        session,
        status_filter=status_filter,
        search=search,
        master_profile_id=master_profile_id,
        platform=platform,
        has_deadline=has_deadline,
        has_resume=has_resume,
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="workpass-candidaturas.csv"',
        },
    )


@router.post(
    "",
    response_model=ApplicationDetailRead,
    status_code=status.HTTP_201_CREATED,
    summary="Cria manualmente uma candidatura no Kanban",
)
async def create_application(
    payload: ApplicationCreate,
    session: DbSession,
) -> ApplicationDetailRead:
    """Registra candidatura feita diretamente fora do Radar ou via formulario manual."""
    return await application_service.create_manual_application(session, payload)


@router.get(
    "/{application_id}",
    response_model=ApplicationDetailRead,
    summary="Retorna detalhes, historico, curriculos adaptados e e-mails da candidatura",
)
async def get_application_detail(
    application_id: uuid.UUID,
    session: DbSession,
) -> ApplicationDetailRead:
    """Carrega timeline completa de movimentacoes, CVs e eventos IMAP da vaga."""
    return await application_service.get_application_detail(session, application_id)


@router.patch(
    "/{application_id}",
    response_model=ApplicationDetailRead,
    summary="Atualiza notas, prazo, link ou etapa da candidatura",
)
async def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
    session: DbSession,
) -> ApplicationDetailRead:
    """Permite editar informacoes do card e registrar mudanca de etapa se houver."""
    return await application_service.update_application(session, application_id, payload)


@router.post(
    "/{application_id}/move",
    response_model=ApplicationCardRead,
    summary="Move ou reordena um card entre colunas do Kanban (drag-and-drop)",
)
async def move_application(
    application_id: uuid.UUID,
    payload: ApplicationMoveRequest,
    session: DbSession,
) -> ApplicationCardRead:
    """Reindexa board_position na coluna alvo e registra historico de transicao."""
    return await application_service.move_application(session, application_id, payload)


@router.post(
    "/{application_id}/interview-prep",
    response_model=InterviewPrepRead,
    summary="Gera e salva roteiro de preparacao para entrevista ancorado no Perfil Mestre",
)
async def generate_interview_prep(
    application_id: uuid.UUID,
    session: DbSession,
    payload: InterviewPrepGenerateRequest | None = None,
) -> InterviewPrepRead:
    """Usa IA gratuita com grounding factual para gerar perguntas e roteiros STAR."""
    return await interview_prep_service.generate_interview_prep(
        session,
        application_id,
        payload,
    )


@router.get(
    "/{application_id}/interview-prep",
    response_model=InterviewPrepRead,
    summary="Retorna o roteiro de preparacao para entrevista salvo na candidatura",
)
async def get_interview_prep(
    application_id: uuid.UUID,
    session: DbSession,
) -> InterviewPrepRead:
    """Consulta instantanea do roteiro persistido em application.interview_prep."""
    return await interview_prep_service.get_interview_prep(session, application_id)


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Exclui uma candidatura do Kanban",
)
async def delete_application(
    application_id: uuid.UUID,
    session: DbSession,
) -> None:
    """Remove o card de candidatura e seus relacionamentos em cascata."""
    await application_service.delete_application(session, application_id)
