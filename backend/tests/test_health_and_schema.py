"""Testes iniciais de saude da API e integridade das 5 tabelas canonicas."""

from datetime import UTC

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Application,
    ApplicationStatus,
    EmailEvent,
    JobPosting,
    JobSource,
    MasterProfile,
    TailoredResume,
    WorkModel,
)
from app.models.base import utc_now


async def test_healthcheck_returns_ok(api_client: AsyncClient) -> None:
    """Endpoint /health deve confirmar API online e PostgreSQL conectado."""
    response = await api_client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"


async def test_all_five_canonical_tables_and_pgvector_exist(db_session: AsyncSession) -> None:
    """Migracao inicial deve criar as 5 tabelas canonicas e habilitar extensao vector."""
    tables_res = await db_session.execute(
        text(
            "SELECT tablename FROM pg_tables "
            "WHERE schemaname = 'public' ORDER BY tablename"
        )
    )
    table_names = set(tables_res.scalars().all())
    assert {
        "master_profiles",
        "job_postings",
        "applications",
        "tailored_resumes",
        "email_events",
        "alembic_version",
    }.issubset(table_names)

    ext_res = await db_session.execute(
        text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
    )
    assert ext_res.scalar_one_or_none() == "vector"


async def test_models_persist_utc_and_single_default_constraint(
    db_session: AsyncSession,
) -> None:
    """Valida insercao das 5 tabelas, timestamps UTC e indice parcial de perfil padrao."""
    profile_backend = MasterProfile(
        profile_name="Backend",
        target_role="Engenheiro Backend Python",
        is_default=True,
        full_name="Candidato Exemplo",
        email="candidato@example.com",
        phone="+55 11 99999-0000",
        location="Sao Paulo, SP",
        base_summary="Desenvolvedor Python e FastAPI.",
        experiences=[],
        education=[],
        skills={"languages": ["Python"]},
        projects=[],
        certifications=[],
    )
    job = JobPosting(
        dedup_hash="hash-vaga-backend-1",
        source=JobSource.GUPY,
        title="Pessoa Desenvolvedora Python Senior",
        company_name="Empresa Tech BR",
        work_model=WorkModel.REMOTE,
        url="https://exemplo.gupy.io/jobs/123",
        description_raw="Vaga Python FastAPI PostgreSQL Docker",
    )
    db_session.add_all([profile_backend, job])
    await db_session.flush()

    application = Application(
        job_posting_id=job.id,
        company_name=job.company_name,
        role_title=job.title,
        job_url=job.url,
        platform="Gupy",
        status=ApplicationStatus.TAILORING,
        board_position=1,
    )
    db_session.add(application)
    await db_session.flush()

    tailored = TailoredResume(
        master_profile_id=profile_backend.id,
        application_id=application.id,
        job_posting_id=job.id,
        ats_score_before=68,
        ats_score_after=89,
        tailored_content={"summary": "Resumo adaptado"},
        llm_provider_used="gemini-3.6-flash",
    )
    email_event = EmailEvent(
        application_id=application.id,
        message_uid="uid-imap-001",
        sender_email="noreply@gupy.io",
        subject="Atualizacao da sua candidatura",
        received_at=utc_now(),
        snippet="Avancamos com sua candidatura para a etapa de entrevista.",
        detected_status=ApplicationStatus.INTERVIEW,
        confidence_score=0.95,
    )
    db_session.add_all([tailored, email_event])
    await db_session.commit()

    assert profile_backend.created_at.tzinfo == UTC
    assert application.created_at.tzinfo == UTC
    assert tailored.created_at.tzinfo == UTC

    duplicate_default = MasterProfile(
        profile_name="Dados",
        is_default=True,
        full_name="Candidato Exemplo",
        email="candidato@example.com",
        phone="+55 11 99999-0000",
        location="Sao Paulo, SP",
    )
    db_session.add(duplicate_default)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()
