"""Testes do sincronizador IMAP readonly=True, pre-filtro local e conciliacao Kanban."""

from __future__ import annotations

import email.message
import email.utils
import json
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.application import Application
from app.models.email_event import EmailEvent
from app.models.enums import ApplicationStatus
from app.services.imap_tracker import (
    ParsedEmailMessage,
    passes_local_privacy_filter,
    reset_imap_discarded_cache,
    sync_imap_emails,
    test_imap_connection,
)
from app.services.llm_router import reset_llm_telemetry


def _build_raw_rfc822(
    *,
    sender: str,
    subject: str,
    body: str,
    message_id: str,
) -> bytes:
    msg = email.message.EmailMessage()
    msg["From"] = sender
    msg["To"] = "candidato@example.com"
    msg["Subject"] = subject
    msg["Date"] = "Fri, 13 Nov 2026 14:30:00 -0300"
    msg["Message-ID"] = message_id
    msg.set_content(body)
    return msg.as_bytes()


class _FakeImapServer:
    """Servidor IMAP em memoria para validar readonly=True, BODY.PEEK[] e fluxo de leitura."""

    def __init__(self, messages_by_uid: dict[str, bytes]) -> None:
        self.messages_by_uid = messages_by_uid
        self.select_calls: list[tuple[str, bool]] = []
        self.fetch_commands: list[tuple[Any, ...]] = []
        self.closed = False
        self.logged_out = False

    def login(self, user: str, password: str) -> tuple[str, list[Any]]:
        assert user == "candidato@example.com"
        assert password == "senha-app-teste"
        return "OK", [b"Authenticated"]

    def select(self, mailbox: str = "INBOX", readonly: bool = False) -> tuple[str, list[Any]]:
        self.select_calls.append((mailbox, readonly))
        return "OK", [str(len(self.messages_by_uid)).encode("ascii")]

    def response(self, code: str) -> tuple[str, list[Any]]:
        if code == "UIDVALIDITY":
            return "UIDVALIDITY", [b"98765"]
        return code, [None]

    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]:
        cmd = command.lower()
        if cmd == "search":
            uid_list = " ".join(self.messages_by_uid.keys()).encode("ascii")
            return "OK", [uid_list]
        if cmd == "fetch":
            target_uid = args[0]
            fetch_spec = args[1] if len(args) > 1 else ""
            self.fetch_commands.append((target_uid, fetch_spec))
            raw = self.messages_by_uid[target_uid]
            return "OK", [(b"1 (BODY[] {" + str(len(raw)).encode() + b"}", raw), b")"]
        raise AssertionError(f"Comando IMAP inesperado em modo readonly: {command} {args}")

    def close(self) -> tuple[str, list[Any]]:
        self.closed = True
        return "OK", []

    def logout(self) -> tuple[str, list[Any]]:
        self.logged_out = True
        return "BYE", []


@pytest.mark.asyncio
async def test_imap_sync_enforces_readonly_privacy_filter_and_reconciles_kanban(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_llm_telemetry()
    monkeypatch.setattr(settings, "imap_host", "imap.gmail.com")
    monkeypatch.setattr(settings, "imap_port", 993)
    monkeypatch.setattr(settings, "imap_user", "candidato@example.com")
    monkeypatch.setattr(settings, "imap_app_password", "senha-app-teste")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")

    existing_app = Application(
        company_name="Mercado Azul",
        role_title="Desenvolvedor Backend Python",
        platform="Gupy",
        status=ApplicationStatus.APPLIED,
        board_position=0,
        status_history=[],
    )
    db_session.add(existing_app)
    await db_session.commit()

    raw_messages = {
        "101": _build_raw_rfc822(
            sender="Financeiro Banco XYZ <faturas@bancoxyz.com.br>",
            subject="Sua fatura fechou - vencimento dia 20",
            body="Valor total R$ 450,00 disponivel no aplicativo.",
            message_id="<bank-101@bancoxyz.com.br>",
        ),
        "102": _build_raw_rfc822(
            sender="Recrutamento Mercado Azul <no-reply@gupy.io>",
            subject="Convite para Entrevista - Backend Python",
            body=(
                "Ola! Avancamos sua candidatura na Mercado Azul. "
                "Link da reuniao: https://meet.google.com/xyz-1234-abc com Ana Paula."
            ),
            message_id="<gupy-102@gupy.io>",
        ),
        "103": _build_raw_rfc822(
            sender="Talent Team <jobs@greenhouse.io>",
            subject="Desafio Tecnico Backend na Stone",
            body="Voce recebeu nosso teste tecnico com prazo ate 20/11/2026.",
            message_id="<gh-103@greenhouse.io>",
        ),
    }

    fake_servers: list[_FakeImapServer] = []

    def fake_factory(_host: str, _port: int) -> _FakeImapServer:
        srv = _FakeImapServer(raw_messages)
        fake_servers.append(srv)
        return srv

    test_res = await test_imap_connection(imap_factory=fake_factory)
    assert test_res.ok is True
    assert test_res.readonly_verified is True
    assert test_res.inbox_message_count == 3
    assert fake_servers[-1].select_calls == [("INBOX", True)]

    llm_calls_subjects: list[str] = []

    def llm_handler(request: httpx.Request) -> httpx.Response:
        body_text = request.content.decode("utf-8")
        llm_calls_subjects.append(body_text)
        if "Convite para Entrevista" in body_text:
            payload = {
                "is_recruitment_related": True,
                "company_name": "Mercado Azul",
                "role_title": "Desenvolvedor Backend Python",
                "detected_status": "INTERVIEW",
                "confidence_score": 0.95,
                "interview_link": "https://meet.google.com/xyz-1234-abc",
                "deadline": None,
                "recruiter_name": "Ana Paula",
                "action_required": "Confirmar horario da entrevista",
                "summary": "Entrevista agendada na Mercado Azul via Google Meet.",
            }
        else:
            payload = {
                "is_recruitment_related": True,
                "company_name": "Stone",
                "role_title": "Desenvolvedor Backend",
                "detected_status": "TECHNICAL_TEST",
                "confidence_score": 0.89,
                "interview_link": None,
                "deadline": "20/11/2026",
                "recruiter_name": None,
                "action_required": "Entregar desafio tecnico",
                "summary": "Convite de teste tecnico enviado pela Stone.",
            }
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]},
        )

    transport = httpx.MockTransport(llm_handler)
    report1 = await sync_imap_emails(
        db_session,
        imap_factory=fake_factory,
        llm_transport=transport,
    )

    assert report1.scanned_messages == 3
    assert report1.privacy_filtered_skipped == 1
    assert report1.classified_count == 2
    assert report1.applications_updated == 1
    assert report1.applications_created == 1

    # Confirma estritamente readonly=True e BODY.PEEK[] em todas as buscas
    sync_srv = fake_servers[-1]
    assert sync_srv.select_calls == [("INBOX", True)]
    assert all(spec == "(BODY.PEEK[])" for _, spec in sync_srv.fetch_commands)
    assert sync_srv.logged_out is True

    # E-mail bancario jamais pode ter sido enviado para a LLM
    assert len(llm_calls_subjects) == 2
    assert all("fatura fechou" not in call.lower() for call in llm_calls_subjects)

    await db_session.refresh(existing_app)
    assert existing_app.status == ApplicationStatus.INTERVIEW
    assert len(existing_app.status_history) == 1
    assert existing_app.status_history[0]["source"] == "imap"

    apps = list((await db_session.execute(select(Application))).scalars().all())
    stone_app = next(a for a in apps if a.company_name == "Stone")
    assert stone_app.status == ApplicationStatus.TECHNICAL_TEST

    events = list((await db_session.execute(select(EmailEvent))).scalars().all())
    assert len(events) == 2

    # Segunda execucao deve ser 100% idempotente sem chamar LLM nem baixar UID 101 descartado
    report2 = await sync_imap_emails(
        db_session,
        imap_factory=fake_factory,
        llm_transport=transport,
    )
    assert report2.already_processed_skipped == 3
    assert report2.privacy_filtered_skipped == 0
    assert report2.classified_count == 0
    assert fake_servers[-1].fetch_commands == []
    assert len(llm_calls_subjects) == 2


@pytest.mark.asyncio
async def test_email_api_status_events_and_test_connection_endpoints(
    api_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "imap_user", "")
    monkeypatch.setattr(settings, "imap_app_password", "")

    status_resp = await api_client.get("/api/v1/emails/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["imap_configured"] is False

    test_resp = await api_client.post("/api/v1/emails/test-connection", json={})
    assert test_resp.status_code == 200
    assert test_resp.json()["ok"] is False

    events_resp = await api_client.get("/api/v1/emails/events")
    assert events_resp.status_code == 200
    assert events_resp.json() == []


@pytest.mark.asyncio
async def test_imap_privacy_short_company_false_positive_and_stage_non_regression(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_imap_discarded_cache()
    monkeypatch.setattr(settings, "imap_host", "imap.gmail.com")
    monkeypatch.setattr(settings, "imap_port", 993)
    monkeypatch.setattr(settings, "imap_user", "candidato@example.com")
    monkeypatch.setattr(settings, "imap_app_password", "senha-app-teste")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")

    # 1. Empresa curta (<= 4 chars, ex: "vivo") nao pode aprovar fatura sem termo de recrutamento
    unrelated_msg = ParsedEmailMessage(
        message_uid="u-1",
        sender_email="noreply@loja.com.br",
        sender_name="Loja Digital",
        sender_domain="loja.com.br",
        subject="Sua compra foi aprovada",
        received_at=email.utils.parsedate_to_datetime("Fri, 13 Nov 2026 10:00:00 +0000"),
        body_text="Pagamento da fatura vivo no valor de R$ 120,00.",
    )
    allowed, _ = passes_local_privacy_filter(unrelated_msg, {"vivo"})
    assert allowed is False

    # Mas se o assunto mencionar entrevista, deve passar
    interview_msg = ParsedEmailMessage(
        message_uid="u-2",
        sender_email="rh@vivo.com.br",
        sender_name="RH Vivo",
        sender_domain="vivo.com.br",
        subject="Convite de entrevista na Vivo",
        received_at=email.utils.parsedate_to_datetime("Fri, 13 Nov 2026 10:00:00 +0000"),
        body_text="Detalhes da conversa.",
    )
    allowed_ok, _ = passes_local_privacy_filter(interview_msg, {"vivo"})
    assert allowed_ok is True

    # 2. Card ja em INTERVIEW nao regride para SCREENING; "false" string nao cria evento;
    #    max_messages pos-filtro busca UID antigo nao visto quando recentes ja foram vistos.
    app_row = Application(
        company_name="Banco XP",
        role_title="Backend Python",
        platform="Gupy",
        status=ApplicationStatus.INTERVIEW,
        board_position=0,
        status_history=[],
    )
    db_session.add(app_row)
    await db_session.commit()

    already_seen = EmailEvent(
        application_id=app_row.id,
        message_uid="imap.gmail.com:98765:202",
        sender_email="no-reply@gupy.io",
        subject="Confirmacao antiga",
        received_at=email.utils.parsedate_to_datetime("Fri, 13 Nov 2026 09:00:00 +0000"),
        snippet="Recebemos seu curriculo",
        detected_status=ApplicationStatus.APPLIED,
        confidence_score=0.9,
        extracted_metadata={},
    )
    db_session.add(already_seen)
    await db_session.commit()

    raw_msgs = {
        "200": _build_raw_rfc822(
            sender="Recrutamento XP <no-reply@gupy.io>",
            subject="Retorno de triagem - Banco XP",
            body="Estamos avaliando seu perfil na triagem.",
            message_id="<xp-200@gupy.io>",
        ),
        "201": _build_raw_rfc822(
            sender="Newsletter <news@linkedin.com>",
            subject="Dicas de carreira da semana",
            body="Artigos recomendados para voce.",
            message_id="<li-201@linkedin.com>",
        ),
        "202": _build_raw_rfc822(
            sender="no-reply@gupy.io",
            subject="Ja processado",
            body="Ja visto antes.",
            message_id="<xp-202@gupy.io>",
        ),
    }

    fake_srv = _FakeImapServer(raw_msgs)

    async def fake_sync_wrapper(session: AsyncSession, **_kwargs: Any) -> Any:
        def _llm(request: httpx.Request) -> httpx.Response:
            body_text = request.content.decode("utf-8")
            if "Dicas de carreira" in body_text:
                payload = {
                    "is_recruitment_related": "false",
                    "company_name": "LinkedIn",
                    "role_title": "Newsletter",
                    "detected_status": "APPLIED",
                    "confidence_score": 0.95,
                    "summary": "Newsletter",
                }
            else:
                payload = {
                    "is_recruitment_related": True,
                    "company_name": "Banco XP",
                    "role_title": "Backend Python",
                    "detected_status": "SCREENING",
                    "confidence_score": 0.9,
                    "summary": "Triagem em andamento.",
                }
            return httpx.Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]},
            )

        return await sync_imap_emails(
            session,
            max_messages=2,
            imap_factory=lambda _h, _p: fake_srv,
            llm_transport=httpx.MockTransport(_llm),
        )

    monkeypatch.setattr("app.core.scheduler.sync_imap_emails", fake_sync_wrapper)

    # Chama rota HTTP POST /api/v1/emails/sync
    sync_resp = await api_client.post("/api/v1/emails/sync", json={"max_messages": 2})
    assert sync_resp.status_code == 200
    body = sync_resp.json()
    # UID 202 foi pulado antes do slice max_messages=2, permitindo processar 200 e 201
    assert body["already_processed_skipped"] == 1
    assert body["classified_count"] == 1
    assert body["privacy_filtered_skipped"] == 1  # UID 201 com is_recruitment_related="false"
    assert body["applications_updated"] == 0  # INTERVIEW nao regride para SCREENING

    await db_session.refresh(app_row)
    assert app_row.status == ApplicationStatus.INTERVIEW

    events_resp = await api_client.get("/api/v1/emails/events?limit=10")
    assert events_resp.status_code == 200
    assert len(events_resp.json()) == 2
