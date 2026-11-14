"""Roteador LLM custo zero com fallback automatico: Gemini Free -> Groq Free -> Ollama Local."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

from app.core.config import settings
from app.models.base import utc_now
from app.schemas.tailored_resume import LLMProvidersStatusResponse, LLMProviderStatusItem

logger = logging.getLogger("workpass.llm_router")

GEMINI_API_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

DEFAULT_FALLBACK_ORDER = ("gemini", "groq", "ollama")


class LLMRouterError(RuntimeError):
    """Erro disparado quando todos os provedores gratuitos da cadeia falham."""

    def __init__(self, message: str, attempts: list[dict[str, str]]) -> None:
        super().__init__(message)
        self.attempts = attempts


@dataclass(slots=True)
class LLMResult:
    """Resposta JSON estruturada e rastreabilidade do provedor utilizado."""

    payload: dict[str, Any]
    provider_used: str
    attempts: list[dict[str, str]] = field(default_factory=list)


@dataclass
class _ProviderTelemetry:
    last_status: str = "nao_utilizado"
    last_used_at: datetime | None = None
    last_error: str | None = None


@dataclass
class _LLMRuntimeState:
    last_provider_used: str | None = None
    telemetry: dict[str, _ProviderTelemetry] = field(
        default_factory=lambda: {
            "gemini": _ProviderTelemetry(),
            "groq": _ProviderTelemetry(),
            "ollama": _ProviderTelemetry(),
        }
    )


llm_runtime_state = _LLMRuntimeState()


def reset_llm_telemetry() -> None:
    """Reinicia estado em memoria entre testes isolados."""
    llm_runtime_state.last_provider_used = None
    for key in DEFAULT_FALLBACK_ORDER:
        llm_runtime_state.telemetry[key] = _ProviderTelemetry()


_JSON_DECODER = json.JSONDecoder()
_LEADING_FENCE_RE = re.compile(r"^```(?:json)?\s*", flags=re.IGNORECASE)
_TRAILING_FENCE_RE = re.compile(r"\s*```$")


def _extract_json_dict(raw_text: str) -> dict[str, Any]:
    """Extrai objeto JSON valido mesmo se envolvido em blocos markdown ```json ou texto."""
    cleaned = raw_text.strip()
    if not cleaned:
        raise ValueError("Resposta vazia do modelo.")

    if cleaned.startswith("```"):
        stripped = _LEADING_FENCE_RE.sub("", cleaned, count=1)
        stripped = _TRAILING_FENCE_RE.sub("", stripped, count=1).strip()
        if stripped:
            cleaned = stripped

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    pos = 0
    while True:
        start = cleaned.find("{", pos)
        if start == -1:
            break
        try:
            obj, _end = _JSON_DECODER.raw_decode(cleaned, start)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
        pos = start + 1

    raise ValueError("O provedor nao retornou um objeto JSON valido.")


def _record_attempt(provider: str, status_label: str, error: str | None = None) -> None:
    entry = llm_runtime_state.telemetry.setdefault(provider, _ProviderTelemetry())
    entry.last_status = status_label
    entry.last_used_at = utc_now()
    entry.last_error = error


async def _call_gemini(
    client: httpx.AsyncClient,
    *,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY nao configurada.")

    model = settings.gemini_model.strip() or "gemini-3.6-flash"
    url = GEMINI_API_URL_TEMPLATE.format(model=model)
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    response = await client.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json=body,
    )
    response.raise_for_status()
    data = response.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini nao retornou candidatos.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    raw_text = "".join(str(part.get("text") or "") for part in parts)
    return _extract_json_dict(raw_text), model


async def _call_groq(
    client: httpx.AsyncClient,
    *,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    api_key = settings.groq_api_key.strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY nao configurada.")

    model = settings.groq_model.strip() or "llama-3.3-70b-versatile"
    body = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    response = await client.post(
        GROQ_CHAT_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=body,
    )
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("Groq nao retornou escolhas.")
    raw_text = str((choices[0].get("message") or {}).get("content") or "")
    return _extract_json_dict(raw_text), f"groq/{model}"


async def _call_ollama(
    client: httpx.AsyncClient,
    *,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    base_url = settings.ollama_base_url.strip().rstrip("/") or "http://localhost:11434"
    model = settings.ollama_model.strip() or "llama3.1:8b"
    body = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.2},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    response = await client.post(f"{base_url}/api/chat", json=body)
    response.raise_for_status()
    data = response.json()
    raw_text = str((data.get("message") or {}).get("content") or "")
    return _extract_json_dict(raw_text), f"ollama/{model}"


def _format_provider_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 429:
            return "Cota gratuita excedida (HTTP 429)"
        return f"Erro HTTP {code}"
    if isinstance(exc, httpx.TimeoutException):
        return "Timeout na requisicao ao provedor"
    if isinstance(exc, httpx.ConnectError):
        return "Servico inacessivel no endpoint configurado"
    return str(exc) or type(exc).__name__


async def generate_structured_json(
    *,
    system_prompt: str,
    user_prompt: str,
    fallback_order: tuple[str, ...] = DEFAULT_FALLBACK_ORDER,
    transport: httpx.AsyncBaseTransport | None = None,
    client: httpx.AsyncClient | None = None,
) -> LLMResult:
    """Executa inferencia JSON seguindo cadeia custo zero Gemini -> Groq -> Ollama."""
    attempts: list[dict[str, str]] = []
    timeout = httpx.Timeout(settings.llm_timeout_seconds)

    handlers = {
        "gemini": _call_gemini,
        "groq": _call_groq,
        "ollama": _call_ollama,
    }

    async def _run_with_client(active_client: httpx.AsyncClient) -> LLMResult:
        for provider in fallback_order:
            handler = handlers.get(provider)
            if handler is None:
                continue
            try:
                payload, provider_label = await handler(
                    active_client,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
                _record_attempt(provider, "sucesso", None)
                llm_runtime_state.last_provider_used = provider_label
                attempts.append({"provider": provider, "status": "sucesso"})
                return LLMResult(
                    payload=payload,
                    provider_used=provider_label,
                    attempts=attempts,
                )
            except Exception as exc:
                reason = _format_provider_error(exc)
                _record_attempt(provider, "falha", reason)
                attempts.append({"provider": provider, "status": "falha", "detail": reason})
                logger.warning("Provedor LLM '%s' falhou, tentando fallback: %s", provider, reason)

        summary = "; ".join(
            f"{item['provider']}: {item.get('detail', 'falha')}" for item in attempts
        )
        raise LLMRouterError(
            "Nenhum provedor de IA gratuito respondeu com sucesso. "
            "Configure GEMINI_API_KEY ou GROQ_API_KEY no .env ou inicie o Ollama local. "
            f"Detalhes: {summary}",
            attempts=attempts,
        )

    if client is not None:
        return await _run_with_client(client)

    async with httpx.AsyncClient(timeout=timeout, transport=transport) as owned_client:
        return await _run_with_client(owned_client)


async def get_llm_providers_status(
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> LLMProvidersStatusResponse:
    """Inspeciona configuracao, disponibilidade local do Ollama e telemetria de uso."""
    ollama_reachable = False
    base_url = settings.ollama_base_url.strip().rstrip("/") or "http://localhost:11434"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.0), transport=transport) as client:
            resp = await client.get(f"{base_url}/api/tags")
            ollama_reachable = resp.status_code == 200
    except httpx.HTTPError:
        ollama_reachable = False

    providers = [
        LLMProviderStatusItem(
            provider="gemini",
            model=settings.gemini_model,
            configured=bool(settings.gemini_api_key.strip()),
            reachable=None,
            last_status=llm_runtime_state.telemetry["gemini"].last_status,
            last_used_at=llm_runtime_state.telemetry["gemini"].last_used_at,
            last_error=llm_runtime_state.telemetry["gemini"].last_error,
        ),
        LLMProviderStatusItem(
            provider="groq",
            model=settings.groq_model,
            configured=bool(settings.groq_api_key.strip()),
            reachable=None,
            last_status=llm_runtime_state.telemetry["groq"].last_status,
            last_used_at=llm_runtime_state.telemetry["groq"].last_used_at,
            last_error=llm_runtime_state.telemetry["groq"].last_error,
        ),
        LLMProviderStatusItem(
            provider="ollama",
            model=settings.ollama_model,
            configured=True,
            reachable=ollama_reachable,
            last_status=llm_runtime_state.telemetry["ollama"].last_status,
            last_used_at=llm_runtime_state.telemetry["ollama"].last_used_at,
            last_error=llm_runtime_state.telemetry["ollama"].last_error,
        ),
    ]

    return LLMProvidersStatusResponse(
        fallback_order=["Gemini Free Tier", "Groq Free Tier", "Ollama Local"],
        last_provider_used=llm_runtime_state.last_provider_used,
        providers=providers,
    )
