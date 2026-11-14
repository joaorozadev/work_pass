"""Testes da API /api/v1/settings com mascaramento de segredos e .env isolado."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_settings_masks_secrets_preserves_keys_and_writes_isolated_env(
    api_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_path = Path(settings.env_file_override_path or "")
    env_path.write_text(
        "# Comentario original\nPOSTGRES_USER=workpass\nGEMINI_API_KEY=AIzaSECRETVALUE9999\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(settings, "gemini_api_key", "AIzaSECRETVALUE9999")
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "imap_enabled", False)
    monkeypatch.setattr(settings, "imap_host", "imap.gmail.com")
    monkeypatch.setattr(settings, "imap_port", 993)
    monkeypatch.setattr(settings, "imap_user", "")
    monkeypatch.setattr(settings, "imap_app_password", "")
    monkeypatch.setattr(settings, "scheduler_enabled", False)
    monkeypatch.setattr(settings, "default_search_terms", ["Python Backend"])
    monkeypatch.setattr(settings, "inhire_tenants", ["olist"])

    get_resp = await api_client.get("/api/v1/settings")
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["gemini_api_key_configured"] is True
    assert "SECRETVALUE" not in (body["gemini_api_key_masked"] or "")
    assert "gemini_api_key" not in body
    assert "imap_app_password" not in body

    put_resp = await api_client.put(
        "/api/v1/settings",
        json={
            "gemini_api_key": "",  # vazio sem clear_ nao apaga chave existente
            "groq_api_key": "gsk_TESTGROQSECRETKEY1234",
            "imap_host": "outlook.office365.com",
            "imap_port": 993,
            "imap_user": "dev@outlook.com\nFAKE_INJECTION=1",
            "imap_app_password": "app-password-abcd-1234",
            "default_search_terms": ["Python Backend", "Engenheiro de Dados"],
            "inhire_tenants": ["Cora", "Stone"],
            "scrape_sync_interval_hours": 12,
        },
    )
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["gemini_api_key_configured"] is True
    assert updated["groq_api_key_configured"] is True
    assert "TESTGROQSECRET" not in (updated["groq_api_key_masked"] or "")
    assert updated["imap_host"] == "outlook.office365.com"
    assert updated["imap_user"] == "dev@outlook.comFAKE_INJECTION=1"
    assert updated["imap_app_password_configured"] is True
    assert updated["inhire_tenants"] == ["cora", "stone"]
    assert updated["scrape_sync_interval_hours"] == 12

    env_text = env_path.read_text(encoding="utf-8")
    assert "# Comentario original" in env_text
    assert "POSTGRES_USER=workpass" in env_text
    assert "GEMINI_API_KEY=AIzaSECRETVALUE9999" in env_text
    assert "GROQ_API_KEY=gsk_TESTGROQSECRETKEY1234" in env_text
    assert "\nFAKE_INJECTION=1\n" not in env_text

    clear_resp = await api_client.put(
        "/api/v1/settings",
        json={"clear_groq_api_key": True},
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["groq_api_key_configured"] is False
    assert clear_resp.json()["groq_api_key_masked"] is None


@pytest.mark.asyncio
async def test_settings_env_quoting_rollback_on_io_failure_and_validation_bounds(
    api_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_path = Path(settings.env_file_override_path or "")
    env_path.write_text("POSTGRES_USER=workpass\n", encoding="utf-8")

    # Senha com '#' e espacos deve ser escrita com aspas no .env para nao virar comentario
    put_hash = await api_client.put(
        "/api/v1/settings",
        json={
            "imap_app_password": "abcd #efgh 1234",
            "default_search_terms": ["Python #1", "Dados"],
        },
    )
    assert put_hash.status_code == 200
    env_text = env_path.read_text(encoding="utf-8")
    assert "IMAP_APP_PASSWORD='abcd #efgh 1234'" in env_text
    assert "DEFAULT_SEARCH_TERMS='[\"Python #1\", \"Dados\"]'" in env_text

    # Limite de 6 termos de busca e validacao de esquema HTTP(S) em ollama_base_url
    too_many_terms = await api_client.put(
        "/api/v1/settings",
        json={"default_search_terms": [f"Termo {i}" for i in range(7)]},
    )
    assert too_many_terms.status_code == 422

    bad_ollama = await api_client.put(
        "/api/v1/settings",
        json={"ollama_base_url": "ftp://localhost:11434"},
    )
    assert bad_ollama.status_code == 422

    # Falha de escrita em disco nao deve mutar singleton settings em memoria
    previous_host = settings.imap_host

    def fail_upsert(_path: Path, _updates: dict[str, str]) -> None:
        raise OSError("Disco cheio simulado")

    monkeypatch.setattr("app.services.settings_service._upsert_env_variables", fail_upsert)
    with pytest.raises(OSError):
        await api_client.put("/api/v1/settings", json={"imap_host": "imap.fail.example.com"})
    assert settings.imap_host == previous_host
