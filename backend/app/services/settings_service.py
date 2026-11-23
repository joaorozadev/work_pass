"""Servico de leitura mascarada e persistencia segura das configuracoes no .env local."""

from __future__ import annotations

import asyncio
import json
import os
import re
import tempfile
import threading
import weakref
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.scheduler import reschedule_background_jobs
from app.schemas.settings_schema import AppSettingsRead, AppSettingsUpdate

_ENV_KEY_LINE_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")
_ENV_WRITE_LOCK = threading.Lock()
_ENV_ASYNC_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    weakref.WeakKeyDictionary()
)


def _get_env_async_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _ENV_ASYNC_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _ENV_ASYNC_LOCKS[loop] = lock
    return lock


def _format_env_value(value: str) -> str:
    """Formata valor para .env com quoting seguro quando contem caracteres especiais."""
    if value == "":
        return ""
    if any(ch in value for ch in ("#", "$", '"', "'", "\\", " ", "\t")):
        if "'" not in value:
            return f"'{value}'"
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def mask_secret(raw: str | None) -> str | None:
    """Retorna versao mascarada segura sem revelar segredos pela API."""
    clean = (raw or "").strip()
    if not clean:
        return None
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}...{clean[-4:]}"


def _sanitize_single_line(value: str) -> str:
    """Remove quebras de linha para evitar injecao de variaveis extras no .env."""
    return value.replace("\r", "").replace("\n", "").strip()


def resolve_env_file_path() -> Path:
    """Resolve o arquivo .env local do usuario sem nunca expor credenciais no Git."""
    if settings.env_file_override_path:
        return Path(settings.env_file_override_path)

    cwd_env = Path(".env")
    if cwd_env.exists():
        return cwd_env.resolve()
    parent_env = Path("../.env")
    if parent_env.exists():
        return parent_env.resolve()
    return (Path(__file__).resolve().parents[3] / ".env").resolve()


def _upsert_env_variables(env_path: Path, updates: dict[str, str]) -> None:
    if not updates:
        return
    with _ENV_WRITE_LOCK:
        env_path.parent.mkdir(parents=True, exist_ok=True)
        existing_lines = (
            env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
        )

        remaining = dict(updates)
        rewritten: list[str] = []
        for line in existing_lines:
            match = _ENV_KEY_LINE_RE.match(line)
            if match and match.group(1) in remaining:
                key = match.group(1)
                rewritten.append(f"{key}={_format_env_value(remaining.pop(key))}")
            else:
                rewritten.append(line)

        if remaining:
            if rewritten and rewritten[-1].strip():
                rewritten.append("")
            for key, value in remaining.items():
                rewritten.append(f"{key}={_format_env_value(value)}")

        content = "\n".join(rewritten) + "\n"
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=env_path.parent,
                prefix=".env.tmp.",
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(content)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, env_path)
            tmp_path = None
        finally:
            if tmp_path is not None:
                Path(tmp_path).unlink(missing_ok=True)


def get_masked_settings() -> AppSettingsRead:
    """Retorna configuracoes atuais com chaves de API e Senha de App mascaradas."""
    return AppSettingsRead(
        gemini_api_key_configured=bool(settings.gemini_api_key.strip()),
        gemini_api_key_masked=mask_secret(settings.gemini_api_key),
        gemini_model=settings.gemini_model,
        groq_api_key_configured=bool(settings.groq_api_key.strip()),
        groq_api_key_masked=mask_secret(settings.groq_api_key),
        groq_model=settings.groq_model,
        ollama_base_url=settings.ollama_base_url,
        ollama_model=settings.ollama_model,
        llm_priority_order=settings.llm_priority_order,
        imap_enabled=settings.imap_enabled,
        imap_host=settings.imap_host,
        imap_port=settings.imap_port,
        imap_user=settings.imap_user,
        imap_app_password_configured=bool(settings.imap_app_password.strip()),
        imap_app_password_masked=mask_secret(settings.imap_app_password),
        imap_sync_interval_minutes=settings.imap_sync_interval_minutes,
        imap_lookback_days=settings.imap_lookback_days,
        scheduler_enabled=settings.scheduler_enabled,
        scrape_sync_interval_hours=settings.scrape_sync_interval_hours,
        default_search_country=settings.default_search_country,
        default_search_terms=list(settings.default_search_terms),
        inhire_tenants=list(settings.inhire_tenants),
    )


def _build_settings_updates(
    payload: AppSettingsUpdate,
) -> tuple[dict[str, Any], dict[str, str]]:
    """Prepara alteracoes em memoria e variaveis .env sem mutar o singleton antes do disco."""
    memory_updates: dict[str, Any] = {}
    env_updates: dict[str, str] = {}

    if payload.clear_gemini_api_key:
        memory_updates["gemini_api_key"] = ""
        env_updates["GEMINI_API_KEY"] = ""
    elif payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        clean = _sanitize_single_line(payload.gemini_api_key)
        memory_updates["gemini_api_key"] = clean
        env_updates["GEMINI_API_KEY"] = clean

    if payload.gemini_model is not None:
        clean = _sanitize_single_line(payload.gemini_model)
        memory_updates["gemini_model"] = clean
        env_updates["GEMINI_MODEL"] = clean

    if payload.clear_groq_api_key:
        memory_updates["groq_api_key"] = ""
        env_updates["GROQ_API_KEY"] = ""
    elif payload.groq_api_key is not None and payload.groq_api_key.strip():
        clean = _sanitize_single_line(payload.groq_api_key)
        memory_updates["groq_api_key"] = clean
        env_updates["GROQ_API_KEY"] = clean

    if payload.groq_model is not None:
        clean = _sanitize_single_line(payload.groq_model)
        memory_updates["groq_model"] = clean
        env_updates["GROQ_MODEL"] = clean

    if payload.ollama_base_url is not None:
        clean = _sanitize_single_line(payload.ollama_base_url).rstrip("/")
        memory_updates["ollama_base_url"] = clean
        env_updates["OLLAMA_BASE_URL"] = clean

    if payload.ollama_model is not None:
        clean = _sanitize_single_line(payload.ollama_model)
        memory_updates["ollama_model"] = clean
        env_updates["OLLAMA_MODEL"] = clean

    if payload.llm_priority_order is not None:
        clean = _sanitize_single_line(payload.llm_priority_order)
        memory_updates["llm_priority_order"] = clean
        env_updates["LLM_PRIORITY_ORDER"] = clean

    if payload.imap_enabled is not None:
        memory_updates["imap_enabled"] = payload.imap_enabled
        env_updates["IMAP_ENABLED"] = "true" if payload.imap_enabled else "false"

    if payload.imap_host is not None:
        clean = _sanitize_single_line(payload.imap_host)
        memory_updates["imap_host"] = clean
        env_updates["IMAP_HOST"] = clean

    if payload.imap_port is not None:
        memory_updates["imap_port"] = payload.imap_port
        env_updates["IMAP_PORT"] = str(payload.imap_port)

    if payload.imap_user is not None:
        clean = _sanitize_single_line(payload.imap_user)
        memory_updates["imap_user"] = clean
        env_updates["IMAP_USER"] = clean

    if payload.clear_imap_app_password:
        memory_updates["imap_app_password"] = ""
        env_updates["IMAP_APP_PASSWORD"] = ""
    elif payload.imap_app_password is not None and payload.imap_app_password.strip():
        clean = _sanitize_single_line(payload.imap_app_password)
        memory_updates["imap_app_password"] = clean
        env_updates["IMAP_APP_PASSWORD"] = clean

    if payload.imap_sync_interval_minutes is not None:
        memory_updates["imap_sync_interval_minutes"] = payload.imap_sync_interval_minutes
        env_updates["IMAP_SYNC_INTERVAL_MINUTES"] = str(payload.imap_sync_interval_minutes)

    if payload.imap_lookback_days is not None:
        memory_updates["imap_lookback_days"] = payload.imap_lookback_days
        env_updates["IMAP_LOOKBACK_DAYS"] = str(payload.imap_lookback_days)

    if payload.scheduler_enabled is not None:
        memory_updates["scheduler_enabled"] = payload.scheduler_enabled
        env_updates["SCHEDULER_ENABLED"] = "true" if payload.scheduler_enabled else "false"

    if payload.scrape_sync_interval_hours is not None:
        memory_updates["scrape_sync_interval_hours"] = payload.scrape_sync_interval_hours
        env_updates["SCRAPE_SYNC_INTERVAL_HOURS"] = str(payload.scrape_sync_interval_hours)

    if payload.default_search_country is not None:
        clean = _sanitize_single_line(payload.default_search_country)
        memory_updates["default_search_country"] = clean
        env_updates["DEFAULT_SEARCH_COUNTRY"] = clean

    if payload.default_search_terms is not None:
        cleaned_terms = [
            _sanitize_single_line(term) for term in payload.default_search_terms if term.strip()
        ]
        memory_updates["default_search_terms"] = cleaned_terms
        env_updates["DEFAULT_SEARCH_TERMS"] = json.dumps(cleaned_terms, ensure_ascii=False)

    if payload.inhire_tenants is not None:
        cleaned_tenants = [
            _sanitize_single_line(tenant).lower()
            for tenant in payload.inhire_tenants
            if tenant.strip()
        ]
        memory_updates["inhire_tenants"] = cleaned_tenants
        env_updates["INHIRE_TENANTS"] = json.dumps(cleaned_tenants, ensure_ascii=False)

    return memory_updates, env_updates


def _apply_memory_updates(memory_updates: dict[str, Any]) -> None:
    for attr, value in memory_updates.items():
        setattr(settings, attr, value)


def update_app_settings(payload: AppSettingsUpdate) -> AppSettingsRead:
    """Atualiza .env local atomicamente, aplica em memoria e reconfigura agendadores."""
    memory_updates, env_updates = _build_settings_updates(payload)
    _upsert_env_variables(resolve_env_file_path(), env_updates)
    _apply_memory_updates(memory_updates)
    reschedule_background_jobs()
    return get_masked_settings()


async def update_app_settings_async(payload: AppSettingsUpdate) -> AppSettingsRead:
    """Versao assincrona que serializa escrita atomica do .env fora do event loop."""
    memory_updates, env_updates = _build_settings_updates(payload)
    env_path = resolve_env_file_path()
    async with _get_env_async_lock():
        if env_updates:
            await asyncio.to_thread(_upsert_env_variables, env_path, env_updates)
        _apply_memory_updates(memory_updates)
        reschedule_background_jobs()
    return get_masked_settings()
