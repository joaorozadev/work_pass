"""Gerenciamento de engine e sessao assincrona do PostgreSQL 16."""

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

engine: AsyncEngine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependencia FastAPI que fornece uma AsyncSession por requisicao."""
    async with AsyncSessionLocal() as session:
        yield session


async def check_database_health(session: AsyncSession) -> bool:
    """Executa consulta minima para validar conectividade real com o PostgreSQL."""
    result = await session.execute(text("SELECT 1"))
    return result.scalar_one() == 1
