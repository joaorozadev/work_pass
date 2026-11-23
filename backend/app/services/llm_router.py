"""Roteador LLM custo zero com fila de prioridade por desempenho e fallback automatico."""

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

# Ordem canonica de desempenho (analise + anti-alucinacao + velocidade + cordialidade PT-BR)
PERFORMANCE_MODEL_RANK: tuple[tuple[str, str], ...] = (
    ("gemini", "gemini-4-hydrogen"),
    ("gemini", "gemini-3.8-flash"),
    ("gemini", "gemini-3.6-flash"),
    ("groq", "qwen/qwen3.8-27b"),
    ("groq", "openai/gpt-oss-120b"),
    ("gemini", "gemini-3-flash-preview"),
    ("gemini", "gemini-3.5-flash-lite"),
    ("groq", "llama-3.3-70b-versatile"),
    ("gemini", "gemini-3.1-flash-lite"),
    ("gemini", "gemini-2.5-flash"),
    ("gemini", "gemini-2.5-flash-lite"),
)

_PERFORMANCE_RANK_INDEX: dict[tuple[str, str], int] = {
    (provider, model.lower()): idx for idx, (provider, model) in enumerate(PERFORMANCE_MODEL_RANK)
}

_GROQ_REASONING_PREFIXES = ("qwen/qwen3", "openai/gpt-oss-")


class _MissingProviderKeyError(ValueError):
    """Erro interno indicando ausencia de API key para pular modelos restantes do mesmo provedor."""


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


def parse_model_list(raw: str, default: str) -> list[str]:
    """Converte lista separada por virgulas em nomes unicos mantendo a ordem."""
    items = [item.strip() for item in raw.split(",") if item and item.strip()]
    if not items:
        items = [item.strip() for item in default.split(",") if item and item.strip()]
    return list(dict.fromkeys(items))


def _configured_models_by_provider() -> dict[str, list[str]]:
    return {
        "gemini": parse_model_list(settings.gemini_model, "gemini-4-hydrogen"),
        "groq": parse_model_list(settings.groq_model, "qwen/qwen3.8-27b"),
        "ollama": parse_model_list(settings.ollama_model, "llama3.1:8b"),
    }


def _dedup_queue(items: list[tuple[str, str]]) -> list[tuple[str, str]]:
    seen: set[tuple[str, str]] = set()
    ordered: list[tuple[str, str]] = []
    for provider, model in items:
        key = (provider, model.lower())
        if key not in seen:
            seen.add(key)
            ordered.append((provider, model))
    return ordered


def _rank_candidates_by_performance(
    by_provider: dict[str, list[str]],
    providers: tuple[str, ...],
) -> list[tuple[str, str]]:
    known_cloud: list[tuple[int, str, str]] = []
    custom_cloud: list[tuple[str, str]] = []
    ollama_items: list[tuple[str, str]] = []

    for provider in providers:
        models = by_provider.get(provider, [])
        if provider == "ollama":
            ollama_items.extend(("ollama", model) for model in models)
            continue
        for model in models:
            rank = _PERFORMANCE_RANK_INDEX.get((provider, model.lower()))
            if rank is not None:
                known_cloud.append((rank, provider, model))
            else:
                custom_cloud.append((provider, model))

    known_cloud.sort(key=lambda item: item[0])
    queue = [(provider, model) for _, provider, model in known_cloud]
    queue.extend(custom_cloud)
    queue.extend(ollama_items)
    return _dedup_queue(queue)


def _parse_custom_priority_queue(
    raw_order: str,
    by_provider: dict[str, list[str]],
) -> list[tuple[str, str]]:
    queue: list[tuple[str, str]] = []
    for token in (item.strip() for item in raw_order.split(",")):
        if not token:
            continue
        if token.lower() == "ollama":
            queue.extend(("ollama", model) for model in by_provider["ollama"])
            continue
        if ":" not in token:
            continue
        provider_raw, model_raw = token.split(":", 1)
        provider = provider_raw.strip().lower()
        model = model_raw.strip()
        if provider in by_provider and model:
            queue.append((provider, model))
    return _dedup_queue(queue)


def resolve_execution_queue(
    fallback_order: tuple[str, ...] = DEFAULT_FALLBACK_ORDER,
) -> list[tuple[str, str]]:
    """Resolve a fila ordenada de pares (provedor, modelo) conforme estrategia configurada."""
    by_provider = _configured_models_by_provider()
    allowed_providers = tuple(p for p in fallback_order if p in by_provider)
    if not allowed_providers:
        return []

    mode = (getattr(settings, "llm_priority_order", "performance") or "performance").strip()
    lowered_mode = mode.lower()

    if fallback_order != DEFAULT_FALLBACK_ORDER:
        provider_queue: list[tuple[str, str]] = []
        for provider in allowed_providers:
            if lowered_mode == "provider_first":
                provider_queue.extend((provider, m) for m in by_provider[provider])
            else:
                provider_queue.extend(_rank_candidates_by_performance(by_provider, (provider,)))
        return _dedup_queue(provider_queue)

    if lowered_mode == "provider_first":
        return _dedup_queue(
            [(provider, model) for provider in allowed_providers for model in by_provider[provider]]
        )

    if lowered_mode not in {"", "performance"}:
        custom_queue = _parse_custom_priority_queue(mode, by_provider)
        if custom_queue:
            return custom_queue

    return _rank_candidates_by_performance(by_provider, allowed_providers)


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


def _build_gemini_generation_config(model: str) -> dict[str, Any]:
    """Ajusta generationConfig por familia Gemini para evitar HTTP 400 ou degradacao."""
    lowered = model.strip().lower()
    if lowered.startswith(("gemini-4", "gemini-3.8", "gemini-3.6", "gemini-3-flash")):
        return {
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingLevel": "medium"},
        }
    if lowered.startswith("gemini-3."):
        return {"responseMimeType": "application/json"}
    return {
        "temperature": 0.2,
        "responseMimeType": "application/json",
    }


def _build_groq_body(
    model: str,
    *,
    system_prompt: str,
    user_prompt: str,
) -> dict[str, Any]:
    """Monta payload Groq garantindo compatibilidade JSON com modelos de raciocinio."""
    body: dict[str, Any] = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    lowered = model.strip().lower()
    if lowered.startswith(_GROQ_REASONING_PREFIXES):
        body["reasoning_format"] = "hidden"
        body["reasoning_effort"] = "low"
    return body


async def _call_gemini(
    client: httpx.AsyncClient,
    *,
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise _MissingProviderKeyError("GEMINI_API_KEY nao configurada.")

    url = GEMINI_API_URL_TEMPLATE.format(model=model)
    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": _build_gemini_generation_config(model),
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
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    api_key = settings.groq_api_key.strip()
    if not api_key:
        raise _MissingProviderKeyError("GROQ_API_KEY nao configurada.")

    body = _build_groq_body(model, system_prompt=system_prompt, user_prompt=user_prompt)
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
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any], str]:
    base_url = settings.ollama_base_url.strip().rstrip("/") or "http://localhost:11434"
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
    """Executa inferencia JSON seguindo fila ordenada de modelos gratuitos com fallback."""
    execution_queue = resolve_execution_queue(fallback_order=fallback_order)
    attempts: list[dict[str, str]] = []
    skipped_providers: set[str] = set()
    timeout = httpx.Timeout(settings.llm_timeout_seconds)

    handlers = {
        "gemini": _call_gemini,
        "groq": _call_groq,
        "ollama": _call_ollama,
    }

    async def _run_with_client(active_client: httpx.AsyncClient) -> LLMResult:
        for provider, model in execution_queue:
            if provider in skipped_providers:
                continue
            handler = handlers.get(provider)
            if handler is None:
                continue
            try:
                payload, provider_label = await handler(
                    active_client,
                    model=model,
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
            except _MissingProviderKeyError as exc:
                reason = str(exc)
                skipped_providers.add(provider)
                _record_attempt(provider, "falha", reason)
                attempts.append({"provider": provider, "status": "falha", "detail": reason})
                logger.warning("Provedor '%s' sem chave configurada; pulando modelos.", provider)
            except Exception as exc:
                reason = f"[{model}] {_format_provider_error(exc)}"
                _record_attempt(provider, "falha", reason)
                attempts.append({"provider": provider, "status": "falha", "detail": reason})
                logger.warning(
                    "Modelo '%s' (%s) falhou, tentando proximo na fila: %s",
                    model,
                    provider,
                    reason,
                )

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

    execution_queue = [f"{provider}:{model}" for provider, model in resolve_execution_queue()]

    return LLMProvidersStatusResponse(
        fallback_order=["Gemini Free Tier", "Groq Free Tier", "Ollama Local"],
        last_provider_used=llm_runtime_state.last_provider_used,
        priority_mode=settings.llm_priority_order,
        execution_queue=execution_queue,
        providers=providers,
    )
