"""Sincronizador IMAP estritamente somente leitura com pre-filtro local de privacidade."""

from __future__ import annotations

import asyncio
import email
import email.policy
import hashlib
import imaplib
import json
import logging
import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import Message
from email.utils import parseaddr, parsedate_to_datetime
from typing import Any, Protocol

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.application import Application
from app.models.base import utc_now
from app.models.email_event import EmailEvent
from app.models.enums import ApplicationStatus
from app.schemas.email_tracking import (
    EmailEventListItem,
    EmailSyncReport,
    EmailTestConnectionResponse,
    ImapTestRequest,
)
from app.services.application_service import append_status_transition
from app.services.collectors.deduplicator import (
    normalize_company_name,
    normalize_job_title,
    strip_accents_lower,
)
from app.services.llm_router import LLMRouterError, generate_structured_json

logger = logging.getLogger("workpass.imap")

_IMAP_MONTHS = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)

KNOWN_ATS_DOMAINS: tuple[str, ...] = (
    "gupy.io",
    "inhire.com.br",
    "linkedin.com",
    "vagas.com.br",
    "solides.com.br",
    "kenoby.com",
    "greenhouse.io",
    "lever.co",
    "workday.com",
    "myworkdayjobs.com",
    "pandape.com",
    "ashbyhq.com",
    "breezy.hr",
    "smartrecruiters.com",
    "recruitee.com",
    "teamtailor.com",
    "workable.com",
    "pinpoint.dev",
    "abler.com.br",
    "infojobs.com.br",
    "catho.com.br",
    "geekhunter.com.br",
    "coodesh.com",
    "revelo.com.br",
)

RECRUITMENT_SUBJECT_TERMS: tuple[str, ...] = (
    "processo seletivo",
    "sua candidatura",
    "candidatura recebida",
    "vaga de",
    "vaga para",
    "entrevista",
    "teste tecnico",
    "desafio tecnico",
    "etapa",
    "triagem",
    "retorno sobre",
    "feedback",
    "carta proposta",
    "proposta de trabalho",
    "recrutamento",
    "selecao",
    "talent acquisition",
    "application",
    "interview",
    "coding challenge",
    "technical assessment",
    "offer letter",
)

_RECRUITMENT_SUBJECT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (term, re.compile(rf"\b{re.escape(term)}\b")) for term in RECRUITMENT_SUBJECT_TERMS
)

_DISCARDED_UIDS_LIMIT = 5000
_discarded_uids_cache: dict[str, set[str]] = {}
_discarded_uids_order: dict[str, deque[str]] = {}


def reset_imap_discarded_cache() -> None:
    """Limpa cache em memoria de UIDs descartados (usado entre testes isolados)."""
    _discarded_uids_cache.clear()
    _discarded_uids_order.clear()


def _remember_discarded_uid(account_key: str, message_uid: str) -> None:
    bucket = _discarded_uids_cache.setdefault(account_key, set())
    if message_uid in bucket:
        return
    order = _discarded_uids_order.setdefault(account_key, deque())
    while len(bucket) >= _DISCARDED_UIDS_LIMIT and order:
        oldest = order.popleft()
        bucket.discard(oldest)
    bucket.add(message_uid)
    order.append(message_uid)


def _compile_company_patterns(
    known_companies_normalized: set[str],
) -> list[tuple[str, re.Pattern[str]]]:
    return [
        (company, re.compile(rf"\b{re.escape(company)}\b"))
        for company in known_companies_normalized
        if len(company) >= 3
    ]


_STAGE_PROGRESS_ORDER: dict[ApplicationStatus, int] = {
    ApplicationStatus.SAVED: 0,
    ApplicationStatus.TAILORING: 1,
    ApplicationStatus.APPLIED: 2,
    ApplicationStatus.SCREENING: 3,
    ApplicationStatus.TECHNICAL_TEST: 4,
    ApplicationStatus.INTERVIEW: 5,
    ApplicationStatus.OFFER: 6,
}


class ImapClientProtocol(Protocol):
    """Contrato minimo de cliente IMAP somente leitura para producao e testes."""

    def login(self, user: str, password: str) -> tuple[str, list[Any]]: ...
    def select(self, mailbox: str = "INBOX", readonly: bool = True) -> tuple[str, list[Any]]: ...
    def response(self, code: str) -> tuple[str, list[Any]]: ...
    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]: ...
    def close(self) -> tuple[str, list[Any]]: ...
    def logout(self) -> tuple[str, list[Any]]: ...


ImapFactory = Callable[[str, int], ImapClientProtocol]


@dataclass(slots=True)
class ParsedEmailMessage:
    """Mensagem MIME decodificada localmente em memoria antes do pre-filtro."""

    message_uid: str
    sender_email: str
    sender_name: str | None
    sender_domain: str
    subject: str
    received_at: datetime
    body_text: str


def _default_imap_factory(host: str, port: int) -> ImapClientProtocol:
    return imaplib.IMAP4_SSL(host=host, port=port, timeout=20)


def _format_imap_since_date(dt: datetime) -> str:
    return f"{dt.day:02d}-{_IMAP_MONTHS[dt.month]}-{dt.year}"


def _extract_plain_text(msg: Message) -> str:
    plain_parts: list[str] = []
    html_parts: list[str] = []

    if msg.is_multipart():
        for part in msg.walk():
            disposition = (part.get("Content-Disposition") or "").lower()
            if "attachment" in disposition:
                continue
            ctype = part.get_content_type()
            try:
                content = part.get_content()
            except Exception:
                raw_bytes = part.get_payload(decode=True)
                if not isinstance(raw_bytes, bytes):
                    continue
                charset = part.get_content_charset() or "utf-8"
                content = raw_bytes.decode(charset, errors="replace")

            if not isinstance(content, str):
                continue
            if ctype == "text/plain":
                plain_parts.append(content)
            elif ctype == "text/html":
                html_parts.append(content)
    else:
        try:
            content = msg.get_content()
        except Exception:
            raw_bytes = msg.get_payload(decode=True)
            charset = msg.get_content_charset() or "utf-8"
            content = (
                raw_bytes.decode(charset, errors="replace")
                if isinstance(raw_bytes, bytes)
                else str(raw_bytes or "")
            )
        if msg.get_content_type() == "text/html":
            html_parts.append(str(content))
        else:
            plain_parts.append(str(content))

    if plain_parts:
        combined = "\n".join(plain_parts)
    elif html_parts:
        soup = BeautifulSoup("\n".join(html_parts), "html.parser")
        combined = soup.get_text(" ", strip=True)
    else:
        combined = ""

    return re.sub(r"\s+", " ", combined).strip()


def _parse_received_datetime(raw_date: str | None) -> datetime:
    if not raw_date:
        return utc_now()
    try:
        dt = parsedate_to_datetime(raw_date)
    except Exception:
        return utc_now()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _decode_rfc822_bytes(raw_bytes: bytes, *, uid_key: str) -> ParsedEmailMessage:
    msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(raw_bytes)
    sender_name_raw, sender_addr_raw = parseaddr(str(msg.get("From") or ""))
    sender_email = sender_addr_raw.strip().lower() or "desconhecido@localhost"
    sender_name = sender_name_raw.strip() or None
    sender_domain = sender_email.partition("@")[2].lower()
    subject = str(msg.get("Subject") or "(Sem assunto)").strip()[:500]
    received_at = _parse_received_datetime(msg.get("Date"))
    body_text = _extract_plain_text(msg)[:4000]

    msg_id = str(msg.get("Message-ID") or "").strip()
    if uid_key:
        unique_uid = uid_key
    elif msg_id:
        unique_uid = f"msgid:{msg_id[:200]}"
    else:
        digest = hashlib.sha256(f"{sender_email}|{subject}|{received_at}".encode()).hexdigest()[:24]
        unique_uid = f"hash:{digest}"

    return ParsedEmailMessage(
        message_uid=unique_uid[:255],
        sender_email=sender_email[:255],
        sender_name=sender_name[:255] if sender_name else None,
        sender_domain=sender_domain,
        subject=subject,
        received_at=received_at,
        body_text=body_text,
    )


def _domain_matches_known_ats(sender_domain: str) -> bool:
    domain = sender_domain.strip().lower()
    if not domain:
        return False
    return any(domain == ats or domain.endswith(f".{ats}") for ats in KNOWN_ATS_DOMAINS)


def passes_local_privacy_filter(
    parsed: ParsedEmailMessage,
    known_companies_normalized: set[str],
    *,
    compiled_companies: list[tuple[str, re.Pattern[str]]] | None = None,
) -> tuple[bool, str | None]:
    """Filtra localmente em memoria para bloquear e-mails pessoais/bancarios antes da LLM."""
    if _domain_matches_known_ats(parsed.sender_domain):
        return True, f"ats_domain:{parsed.sender_domain}"

    subject_norm = strip_accents_lower(parsed.subject)
    for term, pattern in _RECRUITMENT_SUBJECT_PATTERNS:
        if pattern.search(subject_norm):
            return True, f"subject_keyword:{term}"

    sender_subject_norm = strip_accents_lower(
        f"{parsed.sender_email} {parsed.sender_name or ''} {parsed.subject}"
    )
    body_norm = strip_accents_lower(parsed.body_text[:1000])
    body_has_recruitment_term = any(
        pattern.search(body_norm) for _, pattern in _RECRUITMENT_SUBJECT_PATTERNS
    )

    company_patterns = (
        compiled_companies
        if compiled_companies is not None
        else _compile_company_patterns(known_companies_normalized)
    )
    for company, pattern in company_patterns:
        if len(company) <= 4:
            if pattern.search(sender_subject_norm):
                return True, f"company_match:{company}"
            if body_has_recruitment_term and pattern.search(body_norm):
                return True, f"company_match:{company}"
        else:
            if pattern.search(sender_subject_norm) or pattern.search(body_norm):
                return True, f"company_match:{company}"

    return False, None


def _test_imap_connection_sync(
    *,
    host: str,
    port: int,
    user: str,
    app_password: str,
    imap_factory: ImapFactory,
) -> EmailTestConnectionResponse:
    conn: ImapClientProtocol | None = None
    try:
        conn = imap_factory(host, port)
        conn.login(user, app_password)
        select_status, select_data = conn.select("INBOX", readonly=True)
        if select_status != "OK":
            return EmailTestConnectionResponse(
                ok=False,
                host=host,
                port=port,
                readonly_verified=False,
                message=(
                    "Conectado ao servidor, mas nao foi possivel abrir a INBOX em modo leitura."
                ),
            )
        count: int | None = None
        if select_data and isinstance(select_data[0], (bytes, str)):
            raw_num = (
                select_data[0].decode("utf-8", errors="ignore")
                if isinstance(select_data[0], bytes)
                else select_data[0]
            )
            if raw_num.strip().isdigit():
                count = int(raw_num.strip())

        return EmailTestConnectionResponse(
            ok=True,
            host=host,
            port=port,
            readonly_verified=True,
            inbox_message_count=count,
            message=(
                f"Conexao IMAP autenticada com sucesso em modo somente leitura "
                f"(INBOX readonly=True, {count if count is not None else '?'} mensagens)."
            ),
        )
    except imaplib.IMAP4.error as exc:
        logger.warning("Erro de autenticacao/protocolo IMAP: %s", exc)
        return EmailTestConnectionResponse(
            ok=False,
            host=host,
            port=port,
            readonly_verified=False,
            message=(
                "Falha na autenticacao IMAP. Verifique o e-mail e se voce gerou "
                "uma Senha de App valida (IMAP precisa estar ativo no provedor)."
            ),
        )
    except OSError:
        return EmailTestConnectionResponse(
            ok=False,
            host=host,
            port=port,
            readonly_verified=False,
            message=f"Nao foi possivel conectar em {host}:{port}. Confira host, porta e rede.",
        )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            try:
                conn.logout()
            except Exception:
                pass


async def test_imap_connection(
    payload: ImapTestRequest | None = None,
    *,
    imap_factory: ImapFactory | None = None,
) -> EmailTestConnectionResponse:
    """Testa conectividade e selecao readonly=True sem modificar a caixa de entrada."""
    host = (payload.imap_host if payload and payload.imap_host else settings.imap_host).strip()
    port = payload.imap_port if payload and payload.imap_port else settings.imap_port
    user = (payload.imap_user if payload and payload.imap_user else settings.imap_user).strip()
    password = (
        payload.imap_app_password
        if payload and payload.imap_app_password
        else settings.imap_app_password
    ).strip()

    if not host or not user or not password:
        return EmailTestConnectionResponse(
            ok=False,
            host=host or settings.imap_host,
            port=port,
            readonly_verified=False,
            message="Informe o servidor IMAP, o e-mail e a Senha de App antes de testar.",
        )

    factory = imap_factory or _default_imap_factory
    return await asyncio.to_thread(
        _test_imap_connection_sync,
        host=host,
        port=port,
        user=user,
        app_password=password,
        imap_factory=factory,
    )


def _fetch_recent_emails_sync(
    *,
    host: str,
    port: int,
    user: str,
    app_password: str,
    lookback_days: int,
    max_messages: int,
    known_uids: set[str],
    imap_factory: ImapFactory,
) -> tuple[list[ParsedEmailMessage], int]:
    """Busca e decodifica apenas novas mensagens via select(readonly=True) + BODY.PEEK[]."""
    conn: ImapClientProtocol | None = None
    fetched_messages: list[ParsedEmailMessage] = []
    skipped_existing = 0

    try:
        conn = imap_factory(host, port)
        conn.login(user, app_password)
        select_status, _ = conn.select("INBOX", readonly=True)
        if select_status != "OK":
            raise RuntimeError("Nao foi possivel abrir a caixa INBOX em modo somente leitura.")

        uidvalidity = "0"
        try:
            uv_status, uv_data = conn.response("UIDVALIDITY")
            if uv_status == "UIDVALIDITY" and uv_data and uv_data[0]:
                raw_uv = (
                    uv_data[0].decode("ascii", errors="ignore")
                    if isinstance(uv_data[0], bytes)
                    else str(uv_data[0])
                )
                if raw_uv.strip().isdigit():
                    uidvalidity = raw_uv.strip()
        except Exception:
            uidvalidity = "0"

        since_str = _format_imap_since_date(utc_now() - timedelta(days=lookback_days))
        search_status, search_data = conn.uid("search", None, f"(SINCE {since_str})")
        if search_status != "OK" or not search_data or not search_data[0]:
            return [], 0

        raw_uid_line = (
            search_data[0].decode("ascii", errors="ignore")
            if isinstance(search_data[0], bytes)
            else str(search_data[0])
        )
        uids = [tok.strip() for tok in raw_uid_line.split() if tok.strip().isdigit()]
        uid_pairs = [(raw_uid, f"{host.lower()}:{uidvalidity}:{raw_uid}") for raw_uid in uids]
        unseen_pairs = [
            (raw_uid, comp_uid) for raw_uid, comp_uid in uid_pairs if comp_uid not in known_uids
        ]
        skipped_existing = len(uid_pairs) - len(unseen_pairs)
        # Mais recentes nao processados primeiro respeitando teto por execucao
        recent_pairs = list(reversed(unseen_pairs[-max_messages:]))

        for raw_uid, composite_uid in recent_pairs:
            fetch_status, fetch_data = conn.uid("fetch", raw_uid, "(BODY.PEEK[])")
            if fetch_status != "OK" or not fetch_data:
                continue

            raw_bytes: bytes | None = None
            for part in fetch_data:
                if isinstance(part, tuple) and len(part) >= 2 and isinstance(part[1], bytes):
                    raw_bytes = part[1]
                    break
            if not raw_bytes:
                continue

            parsed = _decode_rfc822_bytes(raw_bytes, uid_key=composite_uid)
            fetched_messages.append(parsed)

        return fetched_messages, skipped_existing
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            try:
                conn.logout()
            except Exception:
                pass


def _parse_detected_status(raw_status: Any) -> ApplicationStatus:
    raw = str(raw_status or "").strip().upper()
    aliases = {
        "TRIAGEM": "SCREENING",
        "RH": "SCREENING",
        "TESTE": "TECHNICAL_TEST",
        "TESTE_TECNICO": "TECHNICAL_TEST",
        "ENTREVISTA": "INTERVIEW",
        "PROPOSTA": "OFFER",
        "REJEITADA": "REJECTED",
        "ENCERRADA": "REJECTED",
        "DESISTENCIA": "WITHDRAWN",
        "CANDIDATURA_ENVIADA": "APPLIED",
        "ENVIADA": "APPLIED",
    }
    normalized = aliases.get(raw, raw)
    try:
        return ApplicationStatus(normalized)
    except ValueError:
        return ApplicationStatus.SCREENING


def _should_advance_status(
    current_status: ApplicationStatus,
    detected_status: ApplicationStatus,
) -> bool:
    if current_status == detected_status:
        return False
    if detected_status in {ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN}:
        return True
    if current_status in {ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN}:
        return False
    return _STAGE_PROGRESS_ORDER.get(detected_status, 0) > _STAGE_PROGRESS_ORDER.get(
        current_status, 0
    )


def _match_existing_application(
    applications: list[Application],
    *,
    company_name: str,
    role_title: str,
    sender_domain: str,
) -> Application | None:
    target_company = normalize_company_name(company_name)
    domain_root = strip_accents_lower(sender_domain.split(".")[0]) if sender_domain else ""
    target_role_tokens = set(normalize_job_title(role_title).split())

    candidates: list[tuple[int, Application]] = []
    for app in applications:
        app_comp = normalize_company_name(app.company_name)
        company_score = 0
        if target_company and app_comp == target_company:
            company_score = 3
        elif (
            target_company
            and app_comp
            and (target_company in app_comp or app_comp in target_company)
        ):
            company_score = 2
        elif domain_root and len(domain_root) >= 4 and app_comp and domain_root in app_comp:
            company_score = 1

        if company_score == 0:
            continue

        app_role_tokens = set(normalize_job_title(app.role_title).split())
        role_overlap = len(target_role_tokens & app_role_tokens) if target_role_tokens else 0
        candidates.append((company_score * 10 + role_overlap, app))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: (pair[0], pair[1].last_status_change_at), reverse=True)
    return candidates[0][1]


def _build_classifier_prompts(
    parsed: ParsedEmailMessage,
    applications: list[Application],
) -> tuple[str, str]:
    known_cards = [
        {
            "company_name": app.company_name,
            "role_title": app.role_title,
            "current_status": app.status.value,
        }
        for app in applications[:40]
    ]
    system_prompt = (
        "Voce e um classificador preciso de e-mails de recrutamento e processos "
        "seletivos BR/Global. "
        "Analise o e-mail e responda EXCLUSIVAMENTE um objeto JSON valido com as chaves:\n"
        '{"is_recruitment_related": true|false, "company_name": string, "role_title": string, '
        '"detected_status": "APPLIED"|"SCREENING"|"TECHNICAL_TEST"|'
        '"INTERVIEW"|"OFFER"|"REJECTED"|"WITHDRAWN", '
        '"confidence_score": number (0.0 a 1.0), "interview_link": string|null, '
        '"deadline": string|null, "recruiter_name": string|null, '
        '"action_required": string|null, "summary": string (em PT-BR, max 2 frases)}.'
    )
    user_prompt = (
        f"=== CANDIDATURAS JA EXISTENTES NO KANBAN ===\n"
        f"{json.dumps(known_cards, ensure_ascii=False)}\n\n"
        f"=== E-MAIL RECEBIDO ===\n"
        f"Remetente: {parsed.sender_name or ''} <{parsed.sender_email}>\n"
        f"Assunto: {parsed.subject}\n"
        f"Data UTC: {parsed.received_at.isoformat()}\n"
        f"Corpo:\n{parsed.body_text[:2500]}\n"
    )
    return system_prompt, user_prompt


def _parse_is_recruitment_flag(raw_value: Any) -> bool:
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, (int, float)):
        return bool(raw_value)
    if isinstance(raw_value, str):
        return raw_value.strip().lower() in {"true", "1", "sim", "yes"}
    return False


async def sync_imap_emails(
    session: AsyncSession,
    *,
    lookback_days: int | None = None,
    max_messages: int = 40,
    imap_factory: ImapFactory | None = None,
    llm_transport: httpx.AsyncBaseTransport | None = None,
) -> EmailSyncReport:
    """Sincroniza e-mails em modo readonly=True, aplica pre-filtro local e concilia o Kanban."""
    started_at = utc_now()
    host = settings.imap_host.strip()
    port = settings.imap_port
    user = settings.imap_user.strip()
    password = settings.imap_app_password.strip()

    if not host or not user or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "IMAP nao configurado. Preencha servidor, e-mail e Senha de App "
                "na tela de Configuracoes antes de sincronizar."
            ),
        )

    effective_lookback = lookback_days or max(1, settings.imap_lookback_days)
    account_key = f"{host.lower()}:{user.lower()}"
    known_uids = set((await session.execute(select(EmailEvent.message_uid))).scalars().all())
    discarded_uids = _discarded_uids_cache.get(account_key, set())
    skip_uids = known_uids | discarded_uids

    applications = list(
        (
            await session.execute(
                select(Application).order_by(Application.last_status_change_at.desc())
            )
        )
        .scalars()
        .all()
    )
    known_companies = {
        normalize_company_name(app.company_name)
        for app in applications
        if normalize_company_name(app.company_name)
    }
    compiled_companies = _compile_company_patterns(known_companies)

    factory = imap_factory or _default_imap_factory
    try:
        new_messages, skipped_existing = await asyncio.to_thread(
            _fetch_recent_emails_sync,
            host=host,
            port=port,
            user=user,
            app_password=password,
            lookback_days=effective_lookback,
            max_messages=max_messages,
            known_uids=skip_uids,
            imap_factory=factory,
        )
    except imaplib.IMAP4.error as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Falha de autenticacao ou leitura no servidor IMAP. Teste sua Senha de App.",
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Nao foi possivel conectar ao servidor IMAP {host}:{port}.",
        ) from exc

    report = EmailSyncReport(
        started_at=started_at,
        finished_at=started_at,
        scanned_messages=len(new_messages) + skipped_existing,
        already_processed_skipped=skipped_existing,
    )

    llm_timeout = httpx.Timeout(settings.llm_timeout_seconds)
    async with httpx.AsyncClient(timeout=llm_timeout, transport=llm_transport) as llm_client:
        for parsed in new_messages:
            if parsed.message_uid in skip_uids:
                report.already_processed_skipped += 1
                continue

            allowed, _reason = passes_local_privacy_filter(
                parsed,
                known_companies,
                compiled_companies=compiled_companies,
            )
            if not allowed:
                _remember_discarded_uid(account_key, parsed.message_uid)
                skip_uids.add(parsed.message_uid)
                report.privacy_filtered_skipped += 1
                continue

            sys_prompt, usr_prompt = _build_classifier_prompts(parsed, applications)
            try:
                llm_res = await generate_structured_json(
                    system_prompt=sys_prompt,
                    user_prompt=usr_prompt,
                    client=llm_client,
                )
            except LLMRouterError as exc:
                report.llm_failures += 1
                report.warnings.append(f"'{parsed.subject[:60]}': {exc}")
                continue

            payload = llm_res.payload
            is_recruitment = _parse_is_recruitment_flag(payload.get("is_recruitment_related"))
            try:
                confidence = float(payload.get("confidence_score", 0.0))
            except (TypeError, ValueError):
                confidence = 0.0
            confidence = max(0.0, min(1.0, confidence))

            if not is_recruitment or confidence < 0.55:
                _remember_discarded_uid(account_key, parsed.message_uid)
                skip_uids.add(parsed.message_uid)
                report.privacy_filtered_skipped += 1
                continue

            company_name = str(payload.get("company_name") or "").strip()[:255]
            if not company_name:
                domain_prefix = parsed.sender_domain.split(".")[0].capitalize()
                company_name = domain_prefix or "Empresa via E-mail"

            role_title = str(payload.get("role_title") or "").strip()[:255] or parsed.subject[:180]
            detected_status = _parse_detected_status(payload.get("detected_status"))

            raw_link = str(payload.get("interview_link") or "").strip()
            interview_link = raw_link if raw_link.startswith(("http://", "https://")) else None
            metadata = {
                "interview_link": interview_link,
                "deadline": str(payload.get("deadline") or "").strip() or None,
                "recruiter_name": str(payload.get("recruiter_name") or "").strip() or None,
                "action_required": str(payload.get("action_required") or "").strip() or None,
                "summary": str(payload.get("summary") or "").strip()[:600] or parsed.subject,
                "llm_provider_used": llm_res.provider_used,
            }

            matched_app = _match_existing_application(
                applications,
                company_name=company_name,
                role_title=role_title,
                sender_domain=parsed.sender_domain,
            )

            created_new = False
            advanced_status = False
            try:
                if matched_app is None:
                    now = utc_now()
                    pos_stmt = select(
                        func.coalesce(func.max(Application.board_position), -1)
                    ).where(Application.status == detected_status)
                    next_pos = int((await session.execute(pos_stmt)).scalar_one()) + 1
                    matched_app = Application(
                        job_posting_id=None,
                        company_name=company_name,
                        role_title=role_title,
                        job_url=interview_link,
                        platform="E-mail (IMAP)",
                        status=detected_status,
                        board_position=next_pos,
                        applied_at=parsed.received_at
                        if detected_status != ApplicationStatus.SAVED
                        else None,
                        created_at=now,
                        last_status_change_at=now,
                        status_history=[],
                    )
                    append_status_transition(
                        matched_app,
                        to_status=detected_status,
                        source="imap",
                        note=f"Card criado automaticamente via e-mail: {parsed.subject[:120]}",
                        changed_at=now,
                        from_status_override=None,
                    )
                    session.add(matched_app)
                    await session.flush()
                    created_new = True
                elif _should_advance_status(matched_app.status, detected_status):
                    old_status = matched_app.status
                    append_status_transition(
                        matched_app,
                        to_status=detected_status,
                        source="imap",
                        note=(
                            f"E-mail '{parsed.subject[:100]}' detectou avanco para "
                            f"{detected_status.value}."
                        ),
                        from_status_override=old_status,
                    )
                    advanced_status = True

                event = EmailEvent(
                    application_id=matched_app.id,
                    message_uid=parsed.message_uid,
                    sender_email=parsed.sender_email,
                    sender_name=parsed.sender_name,
                    subject=parsed.subject,
                    received_at=parsed.received_at,
                    snippet=(parsed.body_text[:800] or parsed.subject),
                    detected_status=detected_status,
                    confidence_score=confidence,
                    extracted_metadata=metadata,
                )
                session.add(event)
                await session.commit()
            except Exception as exc:
                await session.rollback()
                logger.exception(
                    "Falha ao persistir evento IMAP uid=%s: %s",
                    parsed.message_uid,
                    exc,
                )
                report.warnings.append(
                    f"Erro ao salvar evento de '{parsed.subject[:60]}': {type(exc).__name__}"
                )
                continue

            if created_new:
                applications.insert(0, matched_app)
                norm_comp = normalize_company_name(company_name)
                if norm_comp and norm_comp not in known_companies:
                    known_companies.add(norm_comp)
                    if len(norm_comp) >= 3:
                        compiled_companies.append(
                            (norm_comp, re.compile(rf"\b{re.escape(norm_comp)}\b"))
                        )
                report.applications_created += 1
            elif advanced_status:
                report.applications_updated += 1

            known_uids.add(parsed.message_uid)
            skip_uids.add(parsed.message_uid)
            report.classified_count += 1

    report.finished_at = utc_now()
    return report


async def list_recent_email_events(
    session: AsyncSession,
    *,
    limit: int = 30,
) -> list[EmailEventListItem]:
    """Lista retornos de e-mail mais recentes com contexto da candidatura no Kanban."""
    stmt = (
        select(EmailEvent, Application)
        .join(Application, EmailEvent.application_id == Application.id)
        .order_by(EmailEvent.received_at.desc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    return [
        EmailEventListItem(
            id=event.id,
            application_id=app.id,
            company_name=app.company_name,
            role_title=app.role_title,
            application_status=app.status,
            message_uid=event.message_uid,
            sender_email=event.sender_email,
            sender_name=event.sender_name,
            subject=event.subject,
            received_at=event.received_at,
            snippet=event.snippet,
            detected_status=event.detected_status,
            confidence_score=event.confidence_score,
            extracted_metadata=dict(event.extracted_metadata or {}),
        )
        for event, app in rows
    ]
