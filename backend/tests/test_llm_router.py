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
