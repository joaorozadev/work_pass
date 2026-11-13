"""Estruturas base e utilitarios compartilhados pelos coletores de vagas."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.models.enums import JobSource, WorkModel
from app.services.collectors.deduplicator import strip_accents_lower

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}


@dataclass(slots=True)
class CollectedJob:
    """Representacao normalizada intermediaria antes da persistencia no banco."""

    source: JobSource
    title: str
    company_name: str
    url: str
    description_raw: str
    external_id: str | None = None
    location: str | None = None
    work_model: WorkModel = WorkModel.UNSPECIFIED
    seniority: str | None = None
    salary_range: str | None = None
    published_at: datetime | None = None


def build_httpx_client(
    timeout_seconds: float | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.AsyncClient:
    """Cria cliente httpx assincrono com headers BR e follow_redirects."""
    timeout = timeout_seconds or settings.collector_http_timeout_seconds
    return httpx.AsyncClient(
        timeout=httpx.Timeout(timeout),
        headers=DEFAULT_HEADERS,
        follow_redirects=True,
        transport=transport,
    )


def clean_html_text(raw: str | None) -> str:
    """Converte HTML de descricoes em texto limpo preservando quebras logicas."""
    if not raw:
        return ""
    unescaped = html.unescape(raw).strip()
    if "<" in unescaped and ">" in unescaped:
        soup = BeautifulSoup(unescaped, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        for br in soup.find_all("br"):
            br.replace_with("\n")
        for block in soup.find_all(["p", "li", "h1", "h2", "h3", "h4", "div", "tr"]):
            block.append("\n")
        text = soup.get_text(" ", strip=False)
    else:
        text = unescaped

    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    compact = "\n".join(line for line in lines if line)
    return re.sub(r"\n{3,}", "\n\n", compact).strip()


def parse_utc_datetime(raw: Any) -> datetime | None:
    """Converte strings ISO, datas ou epoch em datetime UTC timezone-aware."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=UTC) if raw.tzinfo is None else raw.astimezone(UTC)
    if isinstance(raw, date):
        return datetime(raw.year, raw.month, raw.day, tzinfo=UTC)
    if isinstance(raw, (int, float)):
        ts = float(raw)
        if ts > 1e12:
            ts /= 1000.0
        if ts > 0:
            return datetime.fromtimestamp(ts, tz=UTC)
        return None

    text = str(raw).strip()
    if not text or text.lower() in {"nan", "nat", "none", "null"}:
        return None
    normalized = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    except ValueError:
        pass
    try:
        parsed_date = date.fromisoformat(text[:10])
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, tzinfo=UTC)
    except ValueError:
        return None


def slugify_search_term(term: str) -> str:
    """Converte termo de busca livre em slug URL seguro sem acentos."""
    norm = strip_accents_lower(term)
    slug = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return slug or "python"


def map_workplace_type(raw: str | None) -> WorkModel:
    """Normaliza flags de modalidade retornadas pelas APIs Gupy/InHire."""
    val = strip_accents_lower(raw)
    if val in {"remote", "remoto", "home-office", "home office"}:
        return WorkModel.REMOTE
    if val in {"hybrid", "hibrido", "hibrida"}:
        return WorkModel.HYBRID
    if val in {"on-site", "on_site", "onsite", "presencial"}:
        return WorkModel.ONSITE
    return WorkModel.UNSPECIFIED
