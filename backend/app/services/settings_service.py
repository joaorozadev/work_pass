"""Servico de leitura mascarada e persistencia segura das configuracoes no .env local."""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.core.config import settings
from app.core.scheduler import reschedule_background_jobs
from app.schemas.settings_schema import AppSettingsRead, AppSettingsUpdate

_ENV_KEY_LINE_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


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
    env_path.parent.mkdir(parents=True, exist_ok=True)
    existing_lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []

    remaining = dict(updates)
    rewritten: list[str] = []
    for line in existing_lines:
        match = _ENV_KEY_LINE_RE.match(line)
        if match and match.group(1) in remaining:
            key = match.group(1)
            rewritten.append(f"{key}={remaining.pop(key)}")
        else:
            rewritten.append(line)

    if remaining:
        if rewritten and rewritten[-1].strip():
            rewritten.append("")
        for key, value in remaining.items():
            rewritten.append(f"{key}={value}")

    env_path.write_text("\n".join(rewritten) + "\n", encoding="utf-8")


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


def update_app_settings(payload: AppSettingsUpdate) -> AppSettingsRead:
    """Atualiza settings em memoria, persiste no .env local e reconfigura agendadores."""
    env_updates: dict[str, str] = {}

    if payload.clear_gemini_api_key:
        settings.gemini_api_key = ""
        env_updates["GEMINI_API_KEY"] = ""
    elif payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        clean = _sanitize_single_line(payload.gemini_api_key)
        settings.gemini_api_key = clean
        env_updates["GEMINI_API_KEY"] = clean

    if payload.gemini_model is not None:
        clean = _sanitize_single_line(payload.gemini_model)
        settings.gemini_model = clean
        env_updates["GEMINI_MODEL"] = clean

    if payload.clear_groq_api_key:
        settings.groq_api_key = ""
        env_updates["GROQ_API_KEY"] = ""
    elif payload.groq_api_key is not None and payload.groq_api_key.strip():
        clean = _sanitize_single_line(payload.groq_api_key)
        settings.groq_api_key = clean
        env_updates["GROQ_API_KEY"] = clean

    if payload.groq_model is not None:
        clean = _sanitize_single_line(payload.groq_model)
        settings.groq_model = clean
        env_updates["GROQ_MODEL"] = clean

    if payload.ollama_base_url is not None:
        clean = _sanitize_single_line(payload.ollama_base_url).rstrip("/")
        settings.ollama_base_url = clean
        env_updates["OLLAMA_BASE_URL"] = clean

    if payload.ollama_model is not None:
        clean = _sanitize_single_line(payload.ollama_model)
        settings.ollama_model = clean
        env_updates["OLLAMA_MODEL"] = clean

    if payload.imap_enabled is not None:
        settings.imap_enabled = payload.imap_enabled
        env_updates["IMAP_ENABLED"] = "true" if payload.imap_enabled else "false"

    if payload.imap_host is not None:
        clean = _sanitize_single_line(payload.imap_host)
        settings.imap_host = clean
        env_updates["IMAP_HOST"] = clean

    if payload.imap_port is not None:
        settings.imap_port = payload.imap_port
        env_updates["IMAP_PORT"] = str(payload.imap_port)

    if payload.imap_user is not None:
        clean = _sanitize_single_line(payload.imap_user)
        settings.imap_user = clean
        env_updates["IMAP_USER"] = clean

    if payload.clear_imap_app_password:
        settings.imap_app_password = ""
        env_updates["IMAP_APP_PASSWORD"] = ""
    elif payload.imap_app_password is not None and payload.imap_app_password.strip():
        clean = _sanitize_single_line(payload.imap_app_password)
        settings.imap_app_password = clean
        env_updates["IMAP_APP_PASSWORD"] = clean

    if payload.imap_sync_interval_minutes is not None:
        settings.imap_sync_interval_minutes = payload.imap_sync_interval_minutes
        env_updates["IMAP_SYNC_INTERVAL_MINUTES"] = str(payload.imap_sync_interval_minutes)

    if payload.imap_lookback_days is not None:
        settings.imap_lookback_days = payload.imap_lookback_days
        env_updates["IMAP_LOOKBACK_DAYS"] = str(payload.imap_lookback_days)

    if payload.scheduler_enabled is not None:
        settings.scheduler_enabled = payload.scheduler_enabled
        env_updates["SCHEDULER_ENABLED"] = "true" if payload.scheduler_enabled else "false"

    if payload.scrape_sync_interval_hours is not None:
        settings.scrape_sync_interval_hours = payload.scrape_sync_interval_hours
        env_updates["SCRAPE_SYNC_INTERVAL_HOURS"] = str(payload.scrape_sync_interval_hours)

    if payload.default_search_country is not None:
        clean = _sanitize_single_line(payload.default_search_country)
        settings.default_search_country = clean
        env_updates["DEFAULT_SEARCH_COUNTRY"] = clean

    if payload.default_search_terms is not None:
        cleaned_terms = [
            _sanitize_single_line(term) for term in payload.default_search_terms if term.strip()
        ]
        settings.default_search_terms = cleaned_terms
        env_updates["DEFAULT_SEARCH_TERMS"] = json.dumps(cleaned_terms, ensure_ascii=False)

    if payload.inhire_tenants is not None:
        cleaned_tenants = [
            _sanitize_single_line(tenant).lower()
            for tenant in payload.inhire_tenants
            if tenant.strip()
        ]
        settings.inhire_tenants = cleaned_tenants
        env_updates["INHIRE_TENANTS"] = json.dumps(cleaned_tenants, ensure_ascii=False)

    _upsert_env_variables(resolve_env_file_path(), env_updates)
    reschedule_background_jobs()
    return get_masked_settings()
