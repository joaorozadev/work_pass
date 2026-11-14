"""Ponto de entrada FastAPI do WorkPass."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.router import api_router
from app.core.config import settings
from app.core.database import check_database_health, engine, get_db_session
from app.core.scheduler import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(_application: FastAPI) -> AsyncGenerator[None, None]:
    """Gerencia ciclo de vida do agendador APScheduler e pool do banco."""
    start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()
        await engine.dispose()


def create_app() -> FastAPI:
    """Constroi e configura a instancia principal da API FastAPI."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router, prefix=settings.api_v1_prefix)

    @application.get("/health", tags=["Saude"])
    async def healthcheck(
        session: AsyncSession = Depends(get_db_session),  # noqa: B008
    ) -> dict[str, str]:
        """Verifica conectividade da API e do PostgreSQL 16."""
        try:
            ok = await check_database_health(session)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Banco de dados PostgreSQL indisponivel.",
            ) from exc

        if not ok:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Falha ao validar conexao com o PostgreSQL.",
            )
        return {"status": "ok", "database": "connected", "service": settings.app_name}

    return application


app = create_app()
