"""Fixtures e travas de seguranca para executar pytest apenas no banco isolado (porta 5436)."""

import os
from collections.abc import AsyncGenerator, Generator
from pathlib import Path
from urllib.parse import urlparse

import pytest
import pytest_asyncio
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from alembic import command
from app.core import scheduler as scheduler_mod
from app.core.config import Settings, settings
from app.core.database import get_db_session
from app.main import app
from app.services.imap_tracker import reset_imap_discarded_cache
from app.services.llm_router import reset_llm_telemetry


def _validate_isolated_test_db_url(raw_url: str) -> str:
    """Impede categoricamente que testes rodem contra a base de desenvolvimento."""
    parsed = urlparse(raw_url)
    db_name = parsed.path.lstrip("/")
    if parsed.port == 5435 or db_name == "workpass_db" or "test" not in db_name.lower():
        raise RuntimeError(
            "BLOQUEADO: TEST_DATABASE_URL precisa apontar para um banco isolado de testes "
            f"(recebido host={parsed.hostname}, port={parsed.port}, db={db_name})."
        )
    return raw_url


TEST_DB_URL = _validate_isolated_test_db_url(settings.test_database_url)
settings.scheduler_enabled = False


@pytest.fixture(autouse=True)
def isolated_resumes_output_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Garante que testes nunca gravem arquivos em ./data/resumes nem no .env real."""
    monkeypatch.setattr(settings, "resumes_output_dir", str(tmp_path / "resumes"))
    monkeypatch.setattr(settings, "env_file_override_path", str(tmp_path / ".env"))


@pytest.fixture(autouse=True)
def isolate_runtime_singletons() -> Generator[None, None, None]:
    """Faz snapshot/restore do singleton settings e limpa estados globais entre testes."""
    snapshot: dict[str, object] = {}
    for field_name in Settings.model_fields:
        val = getattr(settings, field_name)
        if isinstance(val, list):
            snapshot[field_name] = list(val)
        elif isinstance(val, dict):
            snapshot[field_name] = dict(val)
        else:
            snapshot[field_name] = val

    def _reset_globals() -> None:
        scheduler_mod.runtime_state.is_running = False
        scheduler_mod.runtime_state.last_run_at = None
        scheduler_mod.runtime_state.last_report = None
        scheduler_mod.imap_runtime_state.is_running = False
        scheduler_mod.imap_runtime_state.last_run_at = None
        scheduler_mod.imap_runtime_state.last_report = None
        reset_imap_discarded_cache()
        reset_llm_telemetry()

    _reset_globals()
    try:
        yield
    finally:
        if scheduler_mod.scheduler.running:
            scheduler_mod.shutdown_scheduler()
        for field_name, val in snapshot.items():
            restored = (
                list(val)
                if isinstance(val, list)
                else (dict(val) if isinstance(val, dict) else val)
            )
            setattr(settings, field_name, restored)
        _reset_globals()


@pytest.fixture(scope="session", autouse=True)
def apply_test_migrations() -> Generator[None, None, None]:
    """Aplica todas as migracoes Alembic no container de testes antes da suite."""
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    previous_override = os.environ.get("ALEMBIC_DATABASE_URL")
    os.environ["ALEMBIC_DATABASE_URL"] = TEST_DB_URL
    try:
        command.upgrade(alembic_cfg, "head")
    finally:
        if previous_override is None:
            os.environ.pop("ALEMBIC_DATABASE_URL", None)
        else:
            os.environ["ALEMBIC_DATABASE_URL"] = previous_override
    yield


@pytest_asyncio.fixture
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Cria engine isolado com NullPool para evitar conflitos de event loop entre testes."""
    engine = create_async_engine(TEST_DB_URL, poolclass=NullPool, echo=False)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Fornece sessao limpa na base isolada e limpa as tabelas apos cada teste."""
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE TABLE email_events, tailored_resumes, applications, "
                "job_postings, master_profiles RESTART IDENTITY CASCADE"
            )
        )


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Cliente HTTP assincrono usando a sessao do container de testes."""

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
    app.dependency_overrides.clear()
