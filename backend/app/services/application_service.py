"""Servicos do Painel Kanban de candidaturas e historico de movimentacoes."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.application import Application
from app.models.base import utc_now
from app.models.enums import ApplicationStatus
from app.models.job_posting import JobPosting
from app.schemas.application import (
    ApplicationCardRead,
    ApplicationCreate,
    ApplicationDetailRead,
    ApplicationMoveRequest,
    ApplicationUpdate,
    EmailEventRead,
    KanbanBoardResponse,
    StatusHistoryEntry,
    TailoredResumeSummaryRead,
)


def append_status_transition(
    application: Application,
    *,
    to_status: ApplicationStatus,
    source: str,
    note: str | None = None,
    changed_at: datetime | None = None,
    from_status_override: ApplicationStatus | None = None,
) -> None:
    """Registra transicao de etapa no historico JSONB e ajusta timestamps canonicos."""
    now = changed_at or utc_now()
    history = list(application.status_history or [])
    from_status = from_status_override
    if from_status is None and history:
        from_status = application.status

    entry: dict[str, Any] = {
        "from_status": from_status.value if from_status is not None else None,
        "to_status": to_status.value,
        "changed_at": now.astimezone(UTC).isoformat(),
        "source": source,
    }
    if note:
        entry["note"] = note[:500]
    history.append(entry)

    application.status_history = history
    application.status = to_status
    application.last_status_change_at = now
    if to_status == ApplicationStatus.APPLIED and application.applied_at is None:
        application.applied_at = now


def _load_options():
    return (
        selectinload(Application.tailored_resumes),
        selectinload(Application.email_events),
        selectinload(Application.job_posting),
    )


async def get_application_entity_or_404(
    session: AsyncSession,
    application_id: uuid.UUID,
    *,
    with_relations: bool = False,
) -> Application:
    """Busca Application ou levanta HTTP 404 em PT-BR."""
    if not with_relations:
        entity = await session.get(Application, application_id)
    else:
        stmt = select(Application).where(Application.id == application_id).options(*_load_options())
        entity = (await session.execute(stmt)).scalar_one_or_none()

    if entity is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidatura nao encontrada no Kanban.",
        )
    return entity


def _to_card_read(entity: Application) -> ApplicationCardRead:
    resumes = sorted(
        entity.tailored_resumes,
        key=lambda item: item.created_at,
        reverse=True,
    )
    events = sorted(
        entity.email_events,
        key=lambda item: item.received_at,
        reverse=True,
    )
    latest_resume = resumes[0] if resumes else None
    latest_event = events[0] if events else None
    job_score = entity.job_posting.ats_score if entity.job_posting is not None else None

    return ApplicationCardRead(
        id=entity.id,
        job_posting_id=entity.job_posting_id,
        company_name=entity.company_name,
        role_title=entity.role_title,
        job_url=entity.job_url,
        platform=entity.platform,
        status=entity.status,
        board_position=entity.board_position,
        applied_at=entity.applied_at,
        created_at=entity.created_at,
        last_status_change_at=entity.last_status_change_at,
        next_action_date=entity.next_action_date,
        notes=entity.notes,
        tailored_resumes_count=len(resumes),
        latest_tailored_resume_id=latest_resume.id if latest_resume else None,
        latest_ats_score_after=latest_resume.ats_score_after if latest_resume else None,
        job_ats_score=job_score,
        email_events_count=len(events),
        latest_email_subject=latest_event.subject if latest_event else None,
        latest_email_at=latest_event.received_at if latest_event else None,
    )


def _parse_status_history(raw_items: list[dict[str, Any]] | None) -> list[StatusHistoryEntry]:
    entries: list[StatusHistoryEntry] = []
    for raw in raw_items or []:
        if not isinstance(raw, dict):
            continue
        try:
            entries.append(StatusHistoryEntry.model_validate(raw))
        except Exception:
            continue
    return entries


def _to_detail_read(entity: Application) -> ApplicationDetailRead:
    card = _to_card_read(entity)
    resumes = sorted(
        entity.tailored_resumes,
        key=lambda item: item.created_at,
        reverse=True,
    )
    events = sorted(
        entity.email_events,
        key=lambda item: item.received_at,
        reverse=True,
    )
    history = _parse_status_history(entity.status_history)
    if not history:
        history = [
            StatusHistoryEntry(
                from_status=None,
                to_status=entity.status,
                changed_at=entity.created_at,
                source="sistema",
                note="Card criado no Kanban.",
            )
        ]

    return ApplicationDetailRead(
        **card.model_dump(),
        status_history=history,
        tailored_resumes=[
            TailoredResumeSummaryRead(
                id=r.id,
                master_profile_id=r.master_profile_id,
                ats_score_before=r.ats_score_before,
                ats_score_after=r.ats_score_after,
                llm_provider_used=r.llm_provider_used,
                has_pdf=bool(r.pdf_path),
                has_docx=bool(r.docx_path),
                created_at=r.created_at,
            )
            for r in resumes
        ],
        email_events=[EmailEventRead.model_validate(ev) for ev in events],
    )


async def list_kanban_applications(
    session: AsyncSession,
    *,
    status_filter: ApplicationStatus | None = None,
    search: str | None = None,
) -> KanbanBoardResponse:
    """Lista cards do Kanban ordenados por coluna e board_position."""
    stmt = (
        select(Application)
        .options(*_load_options())
        .order_by(
            Application.status.asc(),
            Application.board_position.asc(),
            Application.last_status_change_at.desc(),
        )
    )
    if status_filter is not None:
        stmt = stmt.where(Application.status == status_filter)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Application.company_name.ilike(pattern) | Application.role_title.ilike(pattern)
        )

    rows = list((await session.execute(stmt)).scalars().all())
    return KanbanBoardResponse(
        items=[_to_card_read(row) for row in rows],
        total=len(rows),
    )


async def create_manual_application(
    session: AsyncSession,
    payload: ApplicationCreate,
) -> ApplicationDetailRead:
    """Cria manualmente um card no Kanban (ex.: candidatura feita diretamente em portal)."""
    if payload.job_posting_id is not None:
        job = await session.get(JobPosting, payload.job_posting_id)
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vaga vinculada nao encontrada.",
            )

    pos_stmt = select(func.coalesce(func.max(Application.board_position), -1)).where(
        Application.status == payload.status
    )
    next_position = int((await session.execute(pos_stmt)).scalar_one()) + 1

    now = utc_now()
    applied_at = payload.applied_at
    if applied_at is None and payload.status == ApplicationStatus.APPLIED:
        applied_at = now

    entity = Application(
        job_posting_id=payload.job_posting_id,
        company_name=payload.company_name,
        role_title=payload.role_title,
        job_url=str(payload.job_url) if payload.job_url else None,
        platform=payload.platform,
        status=payload.status,
        board_position=next_position,
        applied_at=applied_at,
        created_at=now,
        last_status_change_at=now,
        next_action_date=payload.next_action_date,
        notes=payload.notes,
        status_history=[],
    )
    append_status_transition(
        entity,
        to_status=payload.status,
        source="manual",
        note="Candidatura adicionada manualmente no Kanban.",
        changed_at=now,
        from_status_override=None,
    )
    session.add(entity)
    await session.commit()

    hydrated = await get_application_entity_or_404(session, entity.id, with_relations=True)
    return _to_detail_read(hydrated)


async def get_application_detail(
    session: AsyncSession,
    application_id: uuid.UUID,
) -> ApplicationDetailRead:
    """Retorna detalhe completo da candidatura, curriculos adaptados e e-mails."""
    entity = await get_application_entity_or_404(session, application_id, with_relations=True)
    return _to_detail_read(entity)


async def update_application(
    session: AsyncSession,
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
) -> ApplicationDetailRead:
    """Atualiza informacoes, notas, data de acao ou etapa da candidatura."""
    entity = await get_application_entity_or_404(session, application_id, with_relations=False)

    if payload.company_name is not None:
        entity.company_name = payload.company_name
    if payload.role_title is not None:
        entity.role_title = payload.role_title
    if "job_url" in payload.model_fields_set:
        entity.job_url = str(payload.job_url) if payload.job_url else None
    if "platform" in payload.model_fields_set:
        entity.platform = payload.platform
    if "applied_at" in payload.model_fields_set:
        entity.applied_at = payload.applied_at
    if "next_action_date" in payload.model_fields_set:
        entity.next_action_date = payload.next_action_date
    if "notes" in payload.model_fields_set:
        entity.notes = payload.notes

    if payload.status is not None and payload.status != entity.status:
        pos_stmt = select(func.coalesce(func.max(Application.board_position), -1)).where(
            Application.status == payload.status
        )
        next_pos = int((await session.execute(pos_stmt)).scalar_one()) + 1
        old_status = entity.status
        entity.board_position = next_pos
        append_status_transition(
            entity,
            to_status=payload.status,
            source="manual",
            note=payload.status_note,
            from_status_override=old_status,
        )

    await session.commit()
    hydrated = await get_application_entity_or_404(session, entity.id, with_relations=True)
    return _to_detail_read(hydrated)


async def move_application(
    session: AsyncSession,
    application_id: uuid.UUID,
    payload: ApplicationMoveRequest,
) -> ApplicationCardRead:
    """Move e reordena card entre colunas ou dentro da mesma coluna do Kanban."""
    moving = await get_application_entity_or_404(session, application_id, with_relations=False)
    old_status = moving.status
    target_status = payload.status

    if old_status != target_status:
        source_stmt = (
            select(Application)
            .where(Application.status == old_status, Application.id != moving.id)
            .order_by(Application.board_position.asc(), Application.last_status_change_at.desc())
        )
        source_cards = list((await session.execute(source_stmt)).scalars().all())
        for idx, card in enumerate(source_cards):
            card.board_position = idx

    target_stmt = (
        select(Application)
        .where(Application.status == target_status, Application.id != moving.id)
        .order_by(Application.board_position.asc(), Application.last_status_change_at.desc())
    )
    target_cards = list((await session.execute(target_stmt)).scalars().all())

    insert_at = max(0, min(payload.board_position, len(target_cards)))
    target_cards.insert(insert_at, moving)
    for idx, card in enumerate(target_cards):
        card.board_position = idx

    if old_status != target_status:
        append_status_transition(
            moving,
            to_status=target_status,
            source="manual",
            note=payload.note,
            from_status_override=old_status,
        )
    elif payload.note:
        moving.notes = payload.note

    await session.commit()
    hydrated = await get_application_entity_or_404(session, moving.id, with_relations=True)
    return _to_card_read(hydrated)


async def delete_application(
    session: AsyncSession,
    application_id: uuid.UUID,
) -> None:
    """Remove definitivamente um card de candidatura e seus eventos vinculados."""
    entity = await get_application_entity_or_404(session, application_id, with_relations=False)
    await session.delete(entity)
    await session.commit()
