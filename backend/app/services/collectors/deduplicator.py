"""Deduplicacao normalizada de vagas entre portais brasileiros."""

import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

_CONFIDENTIAL_COMPANY_NAMES = {
    "",
    "confidencial",
    "empresa confidencial",
    "sigiloso",
    "empresa sigilosa",
    "nao informada",
    "nao informado",
    "anonima",
    "anonimo",
    "unknown",
    "n/a",
    "na",
}

_CORPORATE_SUFFIXES_RE = re.compile(
    r"\b(?:ltda|me|epp|eireli|inc|llc|gmbh|corp|corporation|limited|ltd|s\.?\s*a\.?|s/a)\b",
    flags=re.IGNORECASE,
)

_TITLE_NOISE_RE = re.compile(
    r"\((?:a|o|s|as|os|m/f|f/m|remoto|remote|hibrido|hybrid|presencial|onsite|pj|clt|pcd)\)"
    r"|\[(?:remoto|remote|hibrido|hybrid|presencial|onsite|pj|clt|pcd)\]"
    r"|\b100%\s*(?:remoto|remote|home\s*office)\b",
    flags=re.IGNORECASE,
)

_TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "refid",
    "trk",
    "trkinfo",
    "trackingid",
    "source",
    "referrer",
}


_NON_ALNUM_SPACE_RE = re.compile(r"[^a-z0-9\s]")
_WHITESPACE_RE = re.compile(r"\s+")
_GENDER_PAREN_RE = re.compile(r"\((?:a|o)\)")
_TITLE_CLEAN_RE = re.compile(r"[^a-z0-9+#.\s]")


def strip_accents_lower(text: str | None) -> str:
    """Remove acentos, converte para minusculas e normaliza espacos."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", text)
    no_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return _WHITESPACE_RE.sub(" ", no_marks).strip().lower()


def normalize_company_name(company_name: str | None) -> str:
    """Normaliza nome da empresa removendo sufixos societarios e pontuacao."""
    cleaned = strip_accents_lower(company_name)
    cleaned = cleaned.replace("&", " e ")
    cleaned = _CORPORATE_SUFFIXES_RE.sub(" ", cleaned)
    cleaned = _NON_ALNUM_SPACE_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    if cleaned in _CONFIDENTIAL_COMPANY_NAMES:
        return ""
    return cleaned


def normalize_job_title(title: str | None) -> str:
    """Normaliza titulo da vaga removendo marcadores de modalidade/genero."""
    cleaned = strip_accents_lower(title)
    cleaned = _TITLE_NOISE_RE.sub(" ", cleaned)
    cleaned = _GENDER_PAREN_RE.sub("", cleaned)
    cleaned = _TITLE_CLEAN_RE.sub(" ", cleaned)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def canonicalize_url(url: str | None) -> str:
    """Remove parametros de rastreamento e barra final para estabilizar URLs."""
    if not url:
        return ""
    raw = url.strip()
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.netloc:
        return raw.lower().rstrip("/")

    clean_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_QUERY_PARAMS and not k.lower().startswith("utm_")
    ]
    clean_query.sort()
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            "",
            urlencode(clean_query),
            "",
        )
    )


def compute_dedup_hash(
    *,
    company_name: str | None,
    title: str,
    url: str = "",
    location: str | None = None,
) -> str:
    """Gera hash SHA-256 deterministico para deduplicar vagas entre portais."""
    norm_company = normalize_company_name(company_name)
    norm_title = normalize_job_title(title)

    if norm_company:
        key = f"{norm_company}|{norm_title}"
    else:
        canon_url = canonicalize_url(url)
        norm_loc = strip_accents_lower(location)
        key = f"confidential|{norm_title}|{canon_url or norm_loc}"

    return hashlib.sha256(key.encode("utf-8")).hexdigest()
