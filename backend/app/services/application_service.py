"""Servicos do Painel Kanban de candidaturas e historico de movimentacoes."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.application import Application
from app.models.base import utc_now
from app.models.email_event import EmailEvent
from app.models.enums import ApplicationStatus
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.models.tailored_resume import TailoredResume
from app.schemas.application import (
    ApplicationCardRead,
    ApplicationCreate,
    ApplicationDetailRead,
    ApplicationMoveRequest,
    ApplicationUpdate,
    EmailEventRead,
    InterviewPrepRead,
    KanbanBoardResponse,
    StatusHistoryEntry,
    TailoredResumeSummaryRead,
)

_BRT_TZ = timezone(timedelta(hours=-3))
_CSV_INJECTION_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
_CSV_HEADERS = (
    "Empresa",
    "Cargo",
    "Perfil",
    "Etapa",
    "Plataforma",
    "Score ATS",
    "Criada em (BRT)",
    "Última Movimentação (BRT)",
    "Próximo Prazo (BRT)",
    "Link da Vaga",
    "Notas",
)
_STATUS_LABELS_PT_BR: dict[ApplicationStatus, str] = {
    ApplicationStatus.SAVED: "Salvas",
    ApplicationStatus.TAILORING: "Adaptando CV",
    ApplicationStatus.APPLIED: "Candidatura Enviada",
    ApplicationStatus.SCREENING: "Triagem / RH",
    ApplicationStatus.TECHNICAL_TEST: "Teste Técnico",
    ApplicationStatus.INTERVIEW: "Entrevista",
    ApplicationStatus.OFFER: "Proposta",
    ApplicationStatus.REJECTED: "Rejeitada",
    ApplicationStatus.WITHDRAWN: "Encerrada / Desistida",
}


def _escape_like(term: str) -> str:
    """Escapa caracteres curinga para consultas LIKE/ILIKE seguras."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _sanitize_csv_cell(value: Any) -> str:
    """Neutraliza formulas em celulas CSV iniciadas por caracteres perigosos."""
    if value is None:
        return ""
    text = str(value)
    if text and (
        text.startswith(_CSV_INJECTION_PREFIXES)
        or text.lstrip(" ").startswith(_CSV_INJECTION_PREFIXES)
    ):
        return f"'{text}"
    return text


def _format_datetime_brt(value: datetime | None) -> str:
    """Converte timestamp UTC para formato brasileiro em UTC-3."""
    if value is None:
        return ""
    aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return aware.astimezone(_BRT_TZ).strftime("%d/%m/%Y %H:%M")


async def _ensure_master_profile_exists(
    session: AsyncSession,
    profile_id: uuid.UUID,
) -> None:
    """Valida existencia do Perfil Mestre antes de vincular ao card (HTTP 404 se ausente)."""
    stmt = select(MasterProfile.id).where(MasterProfile.id == profile_id)
    if (await session.execute(stmt)).scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil Mestre nao encontrado.",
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
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    history = list(application.status_history or [])
    from_status = from_status_override
    if from_status is None and (
        history or (application.status is not None and application.status != to_status)
    ):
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
        selectinload(Application.master_profile).load_only(
            MasterProfile.id,
            MasterProfile.profile_name,
        ),
    )


def _card_load_options():
    """Carrega apenas os campos resumidos necessarios para os cards do Kanban."""
    return (
        selectinload(Application.tailored_resumes).load_only(
            TailoredResume.id,
            TailoredResume.application_id,
            TailoredResume.ats_score_after,
            TailoredResume.created_at,
        ),
        selectinload(Application.email_events).load_only(
            EmailEvent.id,
            EmailEvent.application_id,
            EmailEvent.subject,
            EmailEvent.received_at,
        ),
        selectinload(Application.job_posting).load_only(
            JobPosting.id,
            JobPosting.ats_score,
        ),
        selectinload(Application.master_profile).load_only(
            MasterProfile.id,
            MasterProfile.profile_name,
        ),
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
        stmt = (
            select(Application)
            .where(Application.id == application_id)
            .options(*_load_options())
            .execution_options(populate_existing=True)
        )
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
    master_profile = entity.master_profile if "master_profile" in entity.__dict__ else None

    return ApplicationCardRead(
        id=entity.id,
        job_posting_id=entity.job_posting_id,
        master_profile_id=entity.master_profile_id,
        master_profile_name=master_profile.profile_name if master_profile is not None else None,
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

    interview_prep = (
        InterviewPrepRead.model_validate(entity.interview_prep)
        if entity.interview_prep
        else None
    )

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
        interview_prep=interview_prep,
    )


def _reindex_column_cards(cards: list[Application]) -> None:
    """Ordena e reindexa board_position sequencialmente dentro de uma coluna."""
    cards.sort(key=lambda c: (c.board_position, -c.last_status_change_at.timestamp()))
    for idx, card in enumerate(cards):
        card.board_position = idx


async def _lock_columns_for_update(
    session: AsyncSession,
    statuses: set[ApplicationStatus],
) -> list[Application]:
    """Adquire row locks em ordem deterministica de status/id para evitar deadlocks."""
    ordered_statuses = sorted(statuses, key=lambda s: s.value)
    stmt = (
        select(Application)
        .where(Application.status.in_(ordered_statuses))
        .order_by(Application.status.asc(), Application.id.asc())
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return list((await session.execute(stmt)).scalars().all())


def _build_applications_query(
    *,
    status_filter: ApplicationStatus | None = None,
    search: str | None = None,
    master_profile_id: uuid.UUID | None = None,
    platform: str | None = None,
    has_deadline: bool | None = None,
    has_resume: bool | None = None,
):
    stmt = (
        select(Application)
        .options(*_card_load_options())
        .order_by(
            Application.status.asc(),
            Application.board_position.asc(),
            Application.last_status_change_at.desc(),
        )
    )
    if status_filter is not None:
        stmt = stmt.where(Application.status == status_filter)
    if search and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        stmt = stmt.where(
            Application.company_name.ilike(pattern, escape="\\")
            | Application.role_title.ilike(pattern, escape="\\")
        )
    if master_profile_id is not None:
        stmt = stmt.where(Application.master_profile_id == master_profile_id)
    if platform and platform.strip():
        platform_pattern = f"%{_escape_like(platform.strip())}%"
        stmt = stmt.where(
            Application.platform.is_not(None),
            Application.platform.ilike(platform_pattern, escape="\\"),
        )
    if has_deadline is True:
        stmt = stmt.where(Application.next_action_date.is_not(None))
    elif has_deadline is False:
        stmt = stmt.where(Application.next_action_date.is_(None))
    if has_resume is True:
        stmt = stmt.where(Application.tailored_resumes.any())
    elif has_resume is False:
        stmt = stmt.where(~Application.tailored_resumes.any())
    return stmt


async def list_kanban_applications(
    session: AsyncSession,
    *,
    status_filter: ApplicationStatus | None = None,
    search: str | None = None,
    master_profile_id: uuid.UUID | None = None,
    platform: str | None = None,
    has_deadline: bool | None = None,
    has_resume: bool | None = None,
) -> KanbanBoardResponse:
    """Lista cards do Kanban ordenados por coluna e board_position."""
    stmt = _build_applications_query(
        status_filter=status_filter,
        search=search,
        master_profile_id=master_profile_id,
        platform=platform,
        has_deadline=has_deadline,
        has_resume=has_resume,
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return KanbanBoardResponse(
        items=[_to_card_read(row) for row in rows],
        total=len(rows),
    )


async def export_applications_csv(
    session: AsyncSession,
    *,
    status_filter: ApplicationStatus | None = None,
    search: str | None = None,
    master_profile_id: uuid.UUID | None = None,
    platform: str | None = None,
    has_deadline: bool | None = None,
    has_resume: bool | None = None,
) -> bytes:
    """Exporta candidaturas filtradas em CSV UTF-8 BOM com delimitador ';' e anti-injection."""
    stmt = _build_applications_query(
        status_filter=status_filter,
        search=search,
        master_profile_id=master_profile_id,
        platform=platform,
        has_deadline=has_deadline,
        has_resume=has_resume,
    )
    rows = list((await session.execute(stmt)).scalars().all())

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(_CSV_HEADERS)

    for row in rows:
        card = _to_card_read(row)
        ats_score = (
            card.latest_ats_score_after
            if card.latest_ats_score_after is not None
            else card.job_ats_score
        )
        cells = (
            card.company_name,
            card.role_title,
            card.master_profile_name or "",
            _STATUS_LABELS_PT_BR.get(card.status, card.status.value),
            card.platform or "",
            str(ats_score) if ats_score is not None else "",
            _format_datetime_brt(card.created_at),
            _format_datetime_brt(card.last_status_change_at),
            _format_datetime_brt(card.next_action_date),
            card.job_url or "",
            card.notes or "",
        )
        writer.writerow([_sanitize_csv_cell(cell) for cell in cells])

    return buffer.getvalue().encode("utf-8-sig")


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
    if payload.master_profile_id is not None:
        await _ensure_master_profile_exists(session, payload.master_profile_id)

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
        master_profile_id=payload.master_profile_id,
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

    if "master_profile_id" in payload.model_fields_set and payload.master_profile_id is not None:
        await _ensure_master_profile_exists(session, payload.master_profile_id)

    # Adquire locks com populate_existing=True antes de mutar `entity` em memoria
    locked_cards: list[Application] = []
    if payload.status is not None and payload.status != entity.status:
        old_status = entity.status
        locked_cards = await _lock_columns_for_update(session, {old_status, payload.status})
        if entity.status != old_status and entity.status != payload.status:
            locked_cards = await _lock_columns_for_update(
                session, {entity.status, payload.status}
            )

    if payload.company_name is not None:
        entity.company_name = payload.company_name
    if payload.role_title is not None:
        entity.role_title = payload.role_title
    if "job_url" in payload.model_fields_set:
        entity.job_url = str(payload.job_url) if payload.job_url else None
    if "platform" in payload.model_fields_set:
        entity.platform = payload.platform
    if "master_profile_id" in payload.model_fields_set:
        entity.master_profile_id = payload.master_profile_id
    if "applied_at" in payload.model_fields_set:
        entity.applied_at = payload.applied_at
    if "next_action_date" in payload.model_fields_set:
        entity.next_action_date = payload.next_action_date
    if "notes" in payload.model_fields_set:
        entity.notes = payload.notes

    if payload.status is not None and payload.status != entity.status:
        old_status = entity.status
        source_cards = [
            card for card in locked_cards if card.status == old_status and card.id != entity.id
        ]
        _reindex_column_cards(source_cards)

        target_cards = [
            card
            for card in locked_cards
            if card.status == payload.status and card.id != entity.id
        ]
        next_pos = max((card.board_position for card in target_cards), default=-1) + 1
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
    target_status = payload.status
    locked_cards = await _lock_columns_for_update(session, {moving.status, target_status})

    # Caso outro processo tenha alterado o status de `moving` antes do lock, relocka a nova origem
    if not any(card.id == moving.id for card in locked_cards):
        moving = await get_application_entity_or_404(session, application_id, with_relations=False)
        locked_cards = await _lock_columns_for_update(session, {moving.status, target_status})

    old_status = moving.status
    if old_status != target_status:
        source_cards = [
            card for card in locked_cards if card.status == old_status and card.id != moving.id
        ]
        _reindex_column_cards(source_cards)

    target_cards = [
        card for card in locked_cards if card.status == target_status and card.id != moving.id
    ]
    target_cards.sort(key=lambda c: (c.board_position, -c.last_status_change_at.timestamp()))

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

    await session.commit()
    stmt = (
        select(Application)
        .where(Application.id == moving.id)
        .options(*_card_load_options())
        .execution_options(populate_existing=True)
    )
    hydrated = (await session.execute(stmt)).scalar_one()
    return _to_card_read(hydrated)


async def delete_application(
    session: AsyncSession,
    application_id: uuid.UUID,
) -> None:
    """Remove definitivamente um card de candidatura e seus eventos vinculados."""
    entity = await get_application_entity_or_404(session, application_id, with_relations=False)
    await session.delete(entity)
    await session.commit()
