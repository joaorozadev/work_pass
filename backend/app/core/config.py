"""Configuracoes da aplicacao carregadas via variaveis de ambiente ou .env opcional."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuracoes centrais do backend WorkPass."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "WorkPass API"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(
        default="postgresql+asyncpg://workpass:workpass@localhost:5435/workpass_db"
    )
    test_database_url: str = Field(
        default="postgresql+asyncpg://workpass_test:workpass_test@localhost:5436/workpass_test_db"
    )

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    resumes_output_dir: str = "./data/resumes"
    max_resume_upload_bytes: int = 5 * 1024 * 1024

    gemini_api_key: str = ""
    gemini_model: str = (
        "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.6-flash,"
        "gemini-3-flash-preview,gemini-3.5-flash-lite,"
        "gemini-3.1-flash-lite,gemini-2.5-flash,gemini-2.5-flash-lite"
    )
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.8-27b,openai/gpt-oss-120b,llama-3.3-70b-versatile"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    llm_priority_order: str = "performance"
    llm_timeout_seconds: float = 45.0

    imap_enabled: bool = False
    imap_host: str = "imap.gmail.com"
    imap_port: int = 993
    imap_user: str = ""
    imap_app_password: str = ""
    imap_sync_interval_minutes: int = 30
    imap_lookback_days: int = 30
    env_file_override_path: str | None = None

    scheduler_enabled: bool = True
    scrape_sync_interval_hours: int = 6
    default_search_country: str = "Brazil"
    default_search_terms: list[str] = Field(
        default_factory=lambda: ["Python Backend", "Engenheiro de Dados"]
    )
    inhire_tenants: list[str] = Field(
        default_factory=lambda: [
            "olist",
            "loggi",
            "cora",
            "dock",
            "warren",
            "celcoin",
            "stone",
        ]
    )
    collector_http_timeout_seconds: float = 20.0

    @property
    def resumes_output_path(self) -> Path:
        """Retorna o diretorio de saida para curriculos exportados."""
        return Path(self.resumes_output_dir)


@lru_cache
def get_settings() -> Settings:
    """Retorna instancia cacheada das configuracoes."""
    return Settings()


settings = get_settings()
