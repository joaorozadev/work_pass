"""Testes unitarios para a cadeia de fallback LLM gratuita (Gemini -> Groq -> Ollama)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.core.config import settings
from app.services.llm_router import (
    LLMRouterError,
    generate_structured_json,
    get_llm_providers_status,
    reset_llm_telemetry,
    resolve_execution_queue,
)


@pytest.fixture(autouse=True)
def clean_llm_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_llm_telemetry()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(settings, "groq_api_key", "fake-groq-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.6-flash")
    monkeypatch.setattr(settings, "groq_model", "llama-3.3-70b-versatile")
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:11434")
    monkeypatch.setattr(settings, "ollama_model", "llama3.1:8b")
    monkeypatch.setattr(settings, "llm_priority_order", "performance")


@pytest.mark.asyncio
async def test_llm_router_uses_gemini_first_when_healthy() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "generativelanguage.googleapis.com" in request.url.host:
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": json.dumps({"summary": "OK Gemini"})}]}}
                    ]
                },
            )
        return httpx.Response(500)

    res = await generate_structured_json(
        system_prompt="Responda JSON.",
        user_prompt="Teste",
        transport=httpx.MockTransport(handler),
    )
    assert res.provider_used == "gemini-3.6-flash"
    assert res.payload == {"summary": "OK Gemini"}
    assert res.attempts == [{"provider": "gemini", "status": "sucesso"}]


@pytest.mark.asyncio
async def test_llm_router_falls_back_from_gemini_429_to_groq() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "generativelanguage.googleapis.com" in request.url.host:
            return httpx.Response(429, json={"error": {"message": "Quota exceeded"}})
        if "api.groq.com" in request.url.host:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {"message": {"content": json.dumps({"summary": "Fallback Groq OK"})}}
                    ]
                },
            )
        return httpx.Response(500)

    res = await generate_structured_json(
        system_prompt="Responda JSON.",
        user_prompt="Teste",
        transport=httpx.MockTransport(handler),
    )
    assert res.provider_used == "groq/llama-3.3-70b-versatile"
    assert res.payload == {"summary": "Fallback Groq OK"}
    assert res.attempts[0]["status"] == "falha"
    assert "429" in res.attempts[0]["detail"]


@pytest.mark.asyncio
async def test_llm_router_falls_back_through_groq_timeout_to_ollama_fenced_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "generativelanguage.googleapis.com" in request.url.host:
            return httpx.Response(429, text="rate limit")
        if "api.groq.com" in request.url.host:
            raise httpx.ReadTimeout("Groq timeout", request=request)
        if request.url.path == "/api/chat":
            fenced = 'Aqui esta o resultado:\n```json\n{"summary": "Ollama OK"}\n```'
            return httpx.Response(200, json={"message": {"content": fenced}})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3.1:8b"}]})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    res = await generate_structured_json(
        system_prompt="Responda JSON.",
        user_prompt="Teste",
        transport=transport,
    )
    assert res.provider_used == "ollama/llama3.1:8b"
    assert res.payload == {"summary": "Ollama OK"}

    status_resp = await get_llm_providers_status(transport=transport)
    assert status_resp.last_provider_used == "ollama/llama3.1:8b"
    by_name = {item.provider: item for item in status_resp.providers}
    assert by_name["ollama"].reachable is True
    assert by_name["ollama"].last_status == "sucesso"
    assert by_name["gemini"].last_status == "falha"


@pytest.mark.asyncio
async def test_llm_router_skips_unconfigured_keys_and_raises_helpful_error_when_all_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "groq_api_key", "")

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    with pytest.raises(LLMRouterError) as exc_info:
        await generate_structured_json(
            system_prompt="JSON",
            user_prompt="Teste",
            transport=httpx.MockTransport(handler),
        )
    msg = str(exc_info.value)
    assert "GEMINI_API_KEY" in msg
    assert "Ollama" in msg
    assert len(exc_info.value.attempts) == 3


@pytest.mark.asyncio
async def test_llm_router_raw_decode_handles_backticks_and_trailing_braces() -> None:
    noisy_output = (
        "Segue analise solicitada:\n"
        "```json\n"
        '{"summary": "Use `FastAPI` com {async}", "score": 90}\n'
        "```\n"
        "Observacao extra {ignorar este bloco}."
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if "generativelanguage.googleapis.com" in request.url.host:
            return httpx.Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": noisy_output}]}}]},
            )
        return httpx.Response(500)

    res = await generate_structured_json(
        system_prompt="JSON",
        user_prompt="Teste",
        transport=httpx.MockTransport(handler),
    )
    assert res.payload == {"summary": "Use `FastAPI` com {async}", "score": 90}


@pytest.mark.asyncio
async def test_llm_router_performance_queue_interleaves_and_sets_model_compat_payloads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        settings,
        "gemini_model",
        (
            "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.6-flash,"
            "gemini-3-flash-preview,gemini-3.5-flash-lite"
        ),
    )
    monkeypatch.setattr(
        settings,
        "groq_model",
        "qwen/qwen3.8-27b,openai/gpt-oss-120b,llama-3.3-70b-versatile",
    )
    monkeypatch.setattr(settings, "llm_priority_order", "performance")

    assert resolve_execution_queue() == [
        ("gemini", "gemini-4-hydrogen"),
        ("gemini", "gemini-3.8-flash"),
        ("gemini", "gemini-3.6-flash"),
        ("groq", "qwen/qwen3.8-27b"),
        ("groq", "openai/gpt-oss-120b"),
        ("gemini", "gemini-3-flash-preview"),
        ("gemini", "gemini-3.5-flash-lite"),
        ("groq", "llama-3.3-70b-versatile"),
        ("ollama", "llama3.1:8b"),
    ]

    called_models: list[str] = []
    captured_bodies: dict[str, dict[str, object]] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if "generativelanguage.googleapis.com" in request.url.host:
            model_name = request.url.path.split("/models/")[1].split(":")[0]
            called_models.append(f"gemini:{model_name}")
            captured_bodies[f"gemini:{model_name}"] = body
            return httpx.Response(429, json={"error": {"message": "RPD exhausted"}})
        if "api.groq.com" in request.url.host:
            model_name = str(body["model"])
            called_models.append(f"groq:{model_name}")
            captured_bodies[f"groq:{model_name}"] = body
            if model_name == "qwen/qwen3.8-27b":
                return httpx.Response(
                    200,
                    json={"choices": [{"message": {"content": json.dumps({"ok": True})}}]},
                )
        return httpx.Response(500)

    res = await generate_structured_json(
        system_prompt="JSON",
        user_prompt="Teste",
        transport=httpx.MockTransport(handler),
    )
    assert res.provider_used == "groq/qwen/qwen3.8-27b"
    assert res.payload == {"ok": True}
    assert called_models == [
        "gemini:gemini-4-hydrogen",
        "gemini:gemini-3.8-flash",
        "gemini:gemini-3.6-flash",
        "groq:qwen/qwen3.8-27b",
    ]

    hydrogen_gen_cfg = captured_bodies["gemini:gemini-4-hydrogen"]["generationConfig"]
    assert isinstance(hydrogen_gen_cfg, dict)
    assert "temperature" not in hydrogen_gen_cfg
    assert hydrogen_gen_cfg["thinkingConfig"] == {"thinkingLevel": "medium"}
    assert hydrogen_gen_cfg["responseMimeType"] == "application/json"

    qwen_body = captured_bodies["groq:qwen/qwen3.8-27b"]
    assert qwen_body["reasoning_format"] == "hidden"
    assert qwen_body["reasoning_effort"] == "low"
    assert qwen_body["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_llm_router_cross_provider_fallback_from_groq_back_to_gemini_250k_tpm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        settings,
        "gemini_model",
        "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.6-flash,gemini-3-flash-preview,gemini-3.5-flash-lite",
    )
    monkeypatch.setattr(settings, "groq_model", "qwen/qwen3.8-27b,openai/gpt-oss-120b")
    monkeypatch.setattr(settings, "llm_priority_order", "performance")

    called_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if "generativelanguage.googleapis.com" in request.url.host:
            model_name = request.url.path.split("/models/")[1].split(":")[0]
            called_models.append(f"gemini:{model_name}")
            if model_name == "gemini-3-flash-preview":
                return httpx.Response(
                    200,
                    json={
                        "candidates": [
                            {"content": {"parts": [{"text": json.dumps({"tier": "gemini-3"})}]}}
                        ]
                    },
                )
            return httpx.Response(429)
        if "api.groq.com" in request.url.host:
            model_name = str(body["model"])
            called_models.append(f"groq:{model_name}")
            return httpx.Response(429, json={"error": {"message": "TPM limit"}})
        return httpx.Response(500)

    res = await generate_structured_json(
        system_prompt="JSON",
        user_prompt="Vaga extensa",
        transport=httpx.MockTransport(handler),
    )
    assert res.provider_used == "gemini-3-flash-preview"
    assert res.payload == {"tier": "gemini-3"}
    assert called_models == [
        "gemini:gemini-4-hydrogen",
        "gemini:gemini-3.8-flash",
        "gemini:gemini-3.6-flash",
        "groq:qwen/qwen3.8-27b",
        "groq:openai/gpt-oss-120b",
        "gemini:gemini-3-flash-preview",
    ]


@pytest.mark.asyncio
async def test_llm_router_provider_first_custom_order_and_missing_key_short_circuit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "gemini_model", "gemini-4-hydrogen,gemini-3.8-flash")
    monkeypatch.setattr(settings, "groq_model", "llama-3.3-70b-versatile,openai/gpt-oss-120b")
    monkeypatch.setattr(settings, "llm_priority_order", "provider_first")

    assert resolve_execution_queue() == [
        ("gemini", "gemini-4-hydrogen"),
        ("gemini", "gemini-3.8-flash"),
        ("groq", "llama-3.3-70b-versatile"),
        ("groq", "openai/gpt-oss-120b"),
        ("ollama", "llama3.1:8b"),
    ]

    # Custom explicit order coloca Groq Qwen em 1o e pula Gemini sem chave em apenas 1 tentativa
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(
        settings,
        "llm_priority_order",
        "gemini:gemini-4-hydrogen,gemini:gemini-3.8-flash,groq:llama-3.3-70b-versatile",
    )

    groq_bodies: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if "generativelanguage.googleapis.com" in request.url.host:
            raise AssertionError("Nao deve chamar HTTP Gemini quando GEMINI_API_KEY esta vazia")
        if "api.groq.com" in request.url.host:
            body = json.loads(request.content.decode("utf-8"))
            groq_bodies.append(body)
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": json.dumps({"used": "llama"})}}]},
            )
        return httpx.Response(500)

    res = await generate_structured_json(
        system_prompt="JSON",
        user_prompt="Teste",
        transport=httpx.MockTransport(handler),
    )
    assert res.provider_used == "groq/llama-3.3-70b-versatile"
    assert len(res.attempts) == 2
    assert res.attempts[0]["provider"] == "gemini"
    assert res.attempts[0]["status"] == "falha"
    assert "reasoning_format" not in groq_bodies[0]
    assert "reasoning_effort" not in groq_bodies[0]

    status_resp = await get_llm_providers_status(transport=httpx.MockTransport(handler))
    assert status_resp.priority_mode == settings.llm_priority_order
    assert status_resp.execution_queue == [
        "gemini:gemini-4-hydrogen",
        "gemini:gemini-3.8-flash",
        "groq:llama-3.3-70b-versatile",
    ]
