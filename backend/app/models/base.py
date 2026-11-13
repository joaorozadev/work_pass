"""Base declarativa e utilitarios temporais para os modelos SQLAlchemy 2.0."""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase


def utc_now() -> datetime:
    """Retorna o timestamp atual em UTC com timezone explicito."""
    return datetime.now(UTC)


class Base(AsyncAttrs, DeclarativeBase):
    """Classe base para todos os modelos ORM do WorkPass."""
