"""Testes de integracao da API Kanban (/api/v1/applications) e historico de status."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_event import EmailEvent
from app.models.enums import ApplicationStatus, JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.services.collectors.deduplicator import compute_dedup_hash


@pytest.mark.asyncio
async def test_kanban_create_move_reorder_update_and_delete(
    api_client: httpx.AsyncClient,
) -> None:
    c1 = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Nubank",
            "role_title": "Software Engineer Backend",
            "platform": "Gupy",
            "status": "SAVED",
            "notes": "Vaga prioritaria em Python/Clojure.",
        },
    )
    assert c1.status_code == 201
    app1 = c1.json()
    assert app1["status"] == "SAVED"
    assert len(app1["status_history"]) == 1
    assert app1["status_history"][0]["to_status"] == "SAVED"

    c2 = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Itau Unibanco",
            "role_title": "Engenheiro de Dados",
            "platform": "LinkedIn",
            "status": "APPLIED",
        },
    )
    assert c2.status_code == 201
    app2 = c2.json()
    assert app2["applied_at"] is not None

    c3 = await api_client.post(
        "/api/v1/applications",
        json={
            "company_name": "Stone",
            "role_title": "Backend Python",
            "platform": "InHire",
            "status": "APPLIED",
        },
    )
    assert c3.status_code == 201
    app3 = c3.json()
    assert app3["board_position"] == 1

    # Move app1 (SAVED) para topo (posicao 0) da coluna APPLIED
    move_resp = await api_client.post(
        f"/api/v1/applications/{app1['id']}/move",
        json={"status": "APPLIED", "board_position": 0, "note": "Enviado pela Gupy"},
    )
    assert move_resp.status_code == 200
    moved = move_resp.json()
    assert moved["status"] == "APPLIED"
    assert moved["board_position"] == 0
    assert moved["applied_at"] is not None

    board_resp = await api_client.get("/api/v1/applications?status=APPLIED")
    assert board_resp.status_code == 200
    applied_cards = board_resp.json()["items"]
    assert [c["id"] for c in applied_cards] == [app1["id"], app2["id"], app3["id"]]
    assert [c["board_position"] for c in applied_cards] == [0, 1, 2]

    # Atualiza notas e avanca para INTERVIEW via PATCH
    patch_resp = await api_client.patch(
        f"/api/v1/applications/{app1['id']}",
        json={
            "status": "INTERVIEW",
            "notes": "Entrevista tecnica marcada com lider.",
            "next_action_date": "2026-11-20T14:00:00Z",
            "status_note": "Convite recebido.",
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["status"] == "INTERVIEW"
    assert [h["to_status"] for h in patched["status_history"]] == [
        "SAVED",
        "APPLIED",
        "INTERVIEW",
    ]
    assert patched["notes"] == "Entrevista tecnica marcada com lider."

    del_resp = await api_client.delete(f"/api/v1/applications/{app3['id']}")
    assert del_resp.status_code == 204

    not_found = await api_client.get(f"/api/v1/applications/{uuid.uuid4()}")
    assert not_found.status_code == 404


@pytest.mark.asyncio
async def test_kanban_same_column_reorder_preserves_notes_and_patch_reindexes_source(
    api_client: httpx.AsyncClient,
) -> None:
    created_ids: list[str] = []
    for idx, company in enumerate(("Alpha_100%", "Beta Tech", "Gama Labs")):
        res = await api_client.post(
            "/api/v1/applications",
            json={
                "company_name": company,
                "role_title": f"Engenheiro {idx}",
                "status": "APPLIED",
                "notes": f"Nota original {idx}",
            },
        )
        assert res.status_code == 201
        created_ids.append(res.json()["id"])

    # Reordenar dentro da mesma coluna (0 -> 2) com note nao deve sobrescrever notes do card
    move_down = await api_client.post(
        f"/api/v1/applications/{created_ids[0]}/move",
        json={"status": "APPLIED", "board_position": 2, "note": "Reordenado para baixo"},
    )
    assert move_down.status_code == 200
    assert move_down.json()["notes"] == "Nota original 0"
    assert move_down.json()["board_position"] == 2

    applied = (await api_client.get("/api/v1/applications?status=APPLIED")).json()["items"]
    assert [c["id"] for c in applied] == [created_ids[1], created_ids[2], created_ids[0]]
    assert [c["board_position"] for c in applied] == [0, 1, 2]

    # PATCH mudando status do card na posicao 0 deve reindexar APPLIED para [0, 1] e limpar url
    patch_move = await api_client.patch(
        f"/api/v1/applications/{created_ids[1]}",
        json={"status": "SCREENING", "job_url": ""},
    )
    assert patch_move.status_code == 200
    assert patch_move.json()["status"] == "SCREENING"
    assert patch_move.json()["job_url"] is None

    applied_after = (await api_client.get("/api/v1/applications?status=APPLIED")).json()["items"]
    assert [c["id"] for c in applied_after] == [created_ids[2], created_ids[0]]
    assert [c["board_position"] for c in applied_after] == [0, 1]

    # Busca com curingas literais (% e _) nao deve casar registros alheios
    search_resp = await api_client.get("/api/v1/applications?search=100%25")
    assert search_resp.status_code == 200
    assert [c["id"] for c in search_resp.json()["items"]] == [created_ids[0]]


@pytest.mark.asyncio
async def test_kanban_detail_links_radar_saved_job_and_email_timeline(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    job = JobPosting(
        dedup_hash=compute_dedup_hash(company_name="Cora", title="Backend Python Pleno"),
        source=JobSource.INHIRE,
        title="Backend Python Pleno",
        company_name="Cora",
        location="Remoto",
        work_model=WorkModel.REMOTE,
        url="https://cora.inhire.app/vagas/1",
        description_raw="Python, FastAPI e PostgreSQL.",
        ats_score=85,
        ats_breakdown={},
    )
    db_session.add(job)
    await db_session.commit()

    save_resp = await api_client.post(f"/api/v1/jobs/{job.id}/save-application")
    assert save_resp.status_code == 200
    app_id = save_resp.json()["application_id"]

    event = EmailEvent(
        application_id=uuid.UUID(app_id),
        message_uid="imap.gmail.com:1:100",
        sender_email="talentos@inhire.com.br",
        sender_name="Time de Talentos Cora",
        subject="Avanco para Entrevista Tecnica - Backend Python Pleno",
        received_at=datetime(2026, 11, 13, 18, 0, tzinfo=UTC),
        snippet="Parabens! Gostariamos de agendar uma entrevista tecnica.",
        detected_status=ApplicationStatus.INTERVIEW,
        confidence_score=0.92,
        extracted_metadata={
            "interview_link": "https://meet.google.com/abc-defg-hij",
            "recruiter_name": "Ana Lima",
        },
    )
    db_session.add(event)
    await db_session.commit()

    detail_resp = await api_client.get(f"/api/v1/applications/{app_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["job_ats_score"] == 85
    assert detail["email_events_count"] == 1
    assert detail["email_events"][0]["extracted_metadata"]["recruiter_name"] == "Ana Lima"
    assert detail["status_history"][0]["source"] == "radar"
