"""Schemas Pydantic v2 para leitura mascarada e atualizacao de Configuracoes."""

from __future__ import annotations

from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AppSettingsRead(BaseModel):
    """Configuracoes visiveis para a UI sem expor chaves nem senhas em texto claro."""

    gemini_api_key_configured: bool
    gemini_api_key_masked: str | None = None
    gemini_model: str

    groq_api_key_configured: bool
    groq_api_key_masked: str | None = None
    groq_model: str

    ollama_base_url: str
    ollama_model: str
    llm_priority_order: str

    imap_enabled: bool
    imap_host: str
    imap_port: int
    imap_user: str
    imap_app_password_configured: bool
    imap_app_password_masked: str | None = None
    imap_sync_interval_minutes: int
    imap_lookback_days: int

    scheduler_enabled: bool
    scrape_sync_interval_hours: int
    default_search_country: str
    default_search_terms: list[str]
    inhire_tenants: list[str]


class AppSettingsUpdate(BaseModel):
    """Atualizacao parcial ou completa de preferencias, chaves LLM e IMAP."""

    model_config = ConfigDict(str_strip_whitespace=True)

    gemini_api_key: str | None = Field(default=None, max_length=500)
    clear_gemini_api_key: bool = False
    gemini_model: str | None = Field(default=None, min_length=1, max_length=500)

    groq_api_key: str | None = Field(default=None, max_length=500)
    clear_groq_api_key: bool = False
    groq_model: str | None = Field(default=None, min_length=1, max_length=500)

    ollama_base_url: str | None = Field(default=None, min_length=1, max_length=300)
    ollama_model: str | None = Field(default=None, min_length=1, max_length=120)
    llm_priority_order: str | None = Field(default=None, min_length=1, max_length=1000)

    imap_enabled: bool | None = None
    imap_host: str | None = Field(default=None, min_length=1, max_length=255)
    imap_port: int | None = Field(default=None, ge=1, le=65535)
    imap_user: str | None = Field(default=None, max_length=255)
    imap_app_password: str | None = Field(default=None, max_length=500)
    clear_imap_app_password: bool = False
    imap_sync_interval_minutes: int | None = Field(default=None, ge=5, le=1440)
    imap_lookback_days: int | None = Field(default=None, ge=1, le=180)

    scheduler_enabled: bool | None = None
    scrape_sync_interval_hours: int | None = Field(default=None, ge=1, le=168)
    default_search_country: str | None = Field(default=None, min_length=2, max_length=80)
    default_search_terms: list[str] | None = Field(default=None, max_length=6)
    inhire_tenants: list[str] | None = None

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        clean = value.strip().rstrip("/")
        parsed = urlparse(clean)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(
                "Informe uma URL valida com esquema http:// ou https:// para o Ollama."
            )
        return clean

    @field_validator("default_search_terms")
    @classmethod
    def validate_default_search_terms(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [term.strip() for term in value if term and term.strip()]
        if len(cleaned) > 6:
            raise ValueError("Informe no maximo 6 termos padrao de busca.")
        for term in cleaned:
            if len(term) > 120:
                raise ValueError("Cada termo padrao de busca deve ter no maximo 120 caracteres.")
        return cleaned

    @field_validator("gemini_model", "groq_model")
    @classmethod
    def normalize_model_list(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parts = [item.strip() for item in value.split(",") if item and item.strip()]
        if not parts:
            raise ValueError("Informe ao menos um modelo valido.")
        return ",".join(dict.fromkeys(parts))

    @field_validator("llm_priority_order")
    @classmethod
    def validate_llm_priority_order(cls, value: str | None) -> str | None:
        if value is None:
            return None
        clean = value.strip()
        lowered = clean.lower()
        if lowered in {"performance", "provider_first"}:
            return lowered
        parts = [item.strip() for item in clean.split(",") if item and item.strip()]
        if not parts:
            raise ValueError(
                "Informe 'performance', 'provider_first' ou uma lista provedor:modelo."
            )
        normalized: list[str] = []
        for item in parts:
            if item.lower() == "ollama":
                normalized.append("ollama")
                continue
            if ":" not in item:
                raise ValueError(
                    f"Entrada '{item}' invalida em LLM_PRIORITY_ORDER. "
                    "Use 'performance', 'provider_first' ou 'provedor:modelo'."
                )
            provider, model = item.split(":", 1)
            prov_clean = provider.strip().lower()
            model_clean = model.strip()
            if prov_clean not in {"gemini", "groq", "ollama"} or not model_clean:
                raise ValueError(
                    f"Entrada '{item}' invalida em LLM_PRIORITY_ORDER. "
                    "Provedores suportados: gemini, groq, ollama."
                )
            normalized.append(f"{prov_clean}:{model_clean}")
        return ",".join(dict.fromkeys(normalized))
