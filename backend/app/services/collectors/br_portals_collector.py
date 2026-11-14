"""Coletores leves para portais brasileiros: Programathor, Vagas.com e InHire."""

from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from app.core.config import settings
from app.models.enums import JobSource, WorkModel
from app.services.ats_scorer import infer_seniority, infer_work_model
from app.services.collectors.base import (
    CollectedJob,
    build_httpx_client,
    clean_html_text,
    map_workplace_type,
    parse_utc_datetime,
    slugify_search_term,
)
from app.services.collectors.deduplicator import strip_accents_lower

PROGRAMATHOR_BASE = "https://programathor.com.br"
VAGAS_BASE = "https://www.vagas.com.br"
INHIRE_API_BASE = "https://api.inhire.app/job-posts/public/pages"


def _term_tokens(search_terms: list[str]) -> list[str]:
    tokens: list[str] = []
    seen: set[str] = set()
    stopwords = {"de", "da", "do", "em", "para", "com", "e", "ou", "a", "o"}
    for term in search_terms:
        for word in strip_accents_lower(term).split():
            clean = re.sub(r"[^a-z0-9+#]", "", word)
            if len(clean) >= 2 and clean not in stopwords and clean not in seen:
                seen.add(clean)
                tokens.append(clean)
    return tokens


def _programathor_candidate_paths(search_terms: list[str]) -> list[str]:
    paths: list[str] = []
    seen: set[str] = set()
    for term in search_terms:
        full_slug = slugify_search_term(term)
        for candidate in (f"/jobs-{full_slug}", *[f"/jobs-{t}" for t in _term_tokens([term])]):
            if candidate not in seen:
                seen.add(candidate)
                paths.append(candidate)
    if "/jobs" not in seen:
        paths.append("/jobs")
    return paths


_PROGRAMATHOR_LOCATION_RE = re.compile(
    r"\b(?:remoto|hibrido|presencial|brasil)\b|(?:^|[\s,/\-])(?:sp|rj|mg)\b"
)


def parse_programathor_listing(html_text: str) -> list[dict[str, str]]:
    """Extrai metadados basicos dos cards de listagem do Programathor."""
    soup = BeautifulSoup(html_text, "html.parser")
    cards: list[dict[str, str]] = []
    for cell in soup.select("div.cell-list"):
        link = cell.select_one('a[href^="/jobs/"]')
        if not isinstance(link, Tag):
            continue
        href = str(link.get("href") or "").strip()
        if not href:
            continue
        title_el = cell.select_one("h3") or link
        title = clean_html_text(title_el.get_text(" ", strip=True))
        if not title:
            continue
        spans = [
            clean_html_text(sp.get_text(" ", strip=True))
            for sp in cell.select("span")
            if clean_html_text(sp.get_text(" ", strip=True))
        ]
        company = "Empresa via Programathor"
        location: str | None = None
        for idx, text in enumerate(spans):
            lower = strip_accents_lower(text)
            if idx == 0 and len(text) <= 90 and "salario" not in lower:
                company = text
            elif _PROGRAMATHOR_LOCATION_RE.search(lower):
                location = text

        snippet = clean_html_text(cell.get_text(" ", strip=True))
        cards.append(
            {
                "url": urljoin(PROGRAMATHOR_BASE, href),
                "title": title,
                "company": company,
                "location": location or "",
                "snippet": snippet,
            }
        )
    return cards


def parse_programathor_detail(html_text: str, fallback_snippet: str = "") -> str:
    """Extrai descricao detalhada da pagina de uma vaga no Programathor."""
    soup = BeautifulSoup(html_text, "html.parser")
    containers = soup.select(".line-height-2-4, .job-description, #job-details")
    parts = [clean_html_text(str(node)) for node in containers]
    combined = "\n\n".join(part for part in parts if part)
    return combined or fallback_snippet


async def collect_programathor_jobs(
    *,
    search_terms: list[str],
    results_per_term: int = 10,
    work_model: WorkModel | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[CollectedJob]:
    """Coleta vagas do Programathor por tags/termos e detalha via HTML."""
    semaphore = asyncio.Semaphore(4)
    collected: list[CollectedJob] = []
    seen_urls: set[str] = set()
    limit = max(1, results_per_term)

    async with build_httpx_client(transport=transport) as client:
        candidate_cards: list[dict[str, str]] = []
        path_errors: list[Exception] = []
        for path in _programathor_candidate_paths(search_terms):
            if len(candidate_cards) >= limit * max(1, len(search_terms)):
                break
            try:
                resp = await client.get(urljoin(PROGRAMATHOR_BASE, path))
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                cards = await asyncio.to_thread(parse_programathor_listing, resp.text)
            except httpx.HTTPError as exc:
                path_errors.append(exc)
                continue
            for card in cards:
                if card["url"] not in seen_urls:
                    seen_urls.add(card["url"])
                    candidate_cards.append(card)

        if not candidate_cards and path_errors:
            raise path_errors[0]

        async def _hydrate(card: dict[str, str]) -> CollectedJob:
            async with semaphore:
                description = card["snippet"]
                try:
                    detail_resp = await client.get(card["url"])
                    if detail_resp.status_code == 200:
                        description = await asyncio.to_thread(
                            parse_programathor_detail, detail_resp.text, card["snippet"]
                        )
                except httpx.HTTPError:
                    pass

            combined = f"{card['title']}\n{card['location']}\n{description}"
            detected_wm = infer_work_model(combined)
            ext_match = re.search(r"/jobs/(\d+)", card["url"])
            return CollectedJob(
                source=JobSource.PROGRAMATHOR,
                external_id=ext_match.group(1) if ext_match else None,
                title=card["title"],
                company_name=card["company"],
                location=card["location"]
                or ("Brasil (Remoto)" if detected_wm == WorkModel.REMOTE else None),
                work_model=detected_wm,
                seniority=infer_seniority(card["title"], description),
                url=card["url"],
                description_raw=description or card["title"],
            )

        target_cards = candidate_cards[: limit * max(1, len(search_terms))]
        hydrated = await asyncio.gather(*(_hydrate(c) for c in target_cards))
        for job in hydrated:
            if work_model is None or job.work_model == work_model:
                collected.append(job)

    return collected


def parse_vagas_listing(html_text: str) -> list[dict[str, str]]:
    """Extrai cards da listagem publica do Vagas.com.br."""
    soup = BeautifulSoup(html_text, "html.parser")
    cards: list[dict[str, str]] = []
    for item in soup.select("li.vaga, article.vaga"):
        link = item.select_one("a.link-detalhes-vaga, h2 a")
        if not isinstance(link, Tag):
            continue
        href = str(link.get("href") or "").strip()
        title = clean_html_text(link.get_text(" ", strip=True))
        if not href or not title:
            continue

        company_el = item.select_one(".emprVaga")
        location_el = item.select_one(".vaga-local")
        level_el = item.select_one(".nivelVaga")
        desc_el = item.select_one(".detalhes p, .detalhes")

        cards.append(
            {
                "url": urljoin(VAGAS_BASE, href),
                "title": title,
                "company": clean_html_text(company_el.get_text(" ", strip=True))
                if company_el
                else "Empresa Confidencial",
                "location": clean_html_text(location_el.get_text(" ", strip=True))
                if location_el
                else "",
                "level": clean_html_text(level_el.get_text(" ", strip=True)) if level_el else "",
                "snippet": clean_html_text(desc_el.get_text(" ", strip=True)) if desc_el else "",
            }
        )
    return cards


def parse_vagas_detail(html_text: str, fallback_snippet: str = "") -> str:
    """Extrai descricao da pagina de vaga do Vagas.com.br."""
    soup = BeautifulSoup(html_text, "html.parser")
    blocks = soup.select(".job-description__text, .texto-vaga, .infoVaga")
    parts = [clean_html_text(str(el)) for el in blocks]
    combined = "\n\n".join(p for p in parts if p)
    return combined or fallback_snippet


async def collect_vagas_com_jobs(
    *,
    search_terms: list[str],
    results_per_term: int = 10,
    work_model: WorkModel | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[CollectedJob]:
    """Coleta vagas do Vagas.com.br via busca por slug + leitura de detalhes."""
    semaphore = asyncio.Semaphore(4)
    collected: list[CollectedJob] = []
    seen_urls: set[str] = set()
    limit = max(1, results_per_term)

    async with build_httpx_client(transport=transport) as client:
        candidate_cards: list[dict[str, str]] = []
        term_errors: list[Exception] = []
        for term in search_terms:
            slug = slugify_search_term(term)
            try:
                resp = await client.get(f"{VAGAS_BASE}/vagas-de-{slug}")
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                cards = await asyncio.to_thread(parse_vagas_listing, resp.text)
            except httpx.HTTPError as exc:
                term_errors.append(exc)
                continue
            for card in cards[:limit]:
                if card["url"] not in seen_urls:
                    seen_urls.add(card["url"])
                    candidate_cards.append(card)

        if not candidate_cards and term_errors:
            raise term_errors[0]

        async def _hydrate(card: dict[str, str]) -> CollectedJob:
            async with semaphore:
                description = card["snippet"]
                try:
                    detail_resp = await client.get(card["url"])
                    if detail_resp.status_code == 200:
                        description = await asyncio.to_thread(
                            parse_vagas_detail, detail_resp.text, card["snippet"]
                        )
                except httpx.HTTPError:
                    pass

            combined = f"{card['title']} {card['level']}\n{card['location']}\n{description}"
            detected_wm = infer_work_model(combined)
            ext_match = re.search(r"/vagas/(v\d+)", card["url"])
            return CollectedJob(
                source=JobSource.VAGAS_COM,
                external_id=ext_match.group(1) if ext_match else None,
                title=card["title"],
                company_name=card["company"] or "Empresa Confidencial",
                location=card["location"] or None,
                work_model=detected_wm,
                seniority=infer_seniority(f"{card['title']} {card['level']}", description),
                url=card["url"],
                description_raw=description or card["title"],
            )

        hydrated = await asyncio.gather(*(_hydrate(c) for c in candidate_cards))
        for job in hydrated:
            if work_model is None or job.work_model == work_model:
                collected.append(job)

    return collected


_INHIRE_TECH_HINTS = (
    "desenvolvedor",
    "engenheiro",
    "engineer",
    "developer",
    "dados",
    "data",
    "analytics",
    "backend",
    "software",
    "tech",
    "devops",
    "sre",
    "analista",
    "arquiteto",
)


def _matches_search_tokens(text: str, tokens: list[str]) -> bool:
    if not tokens:
        return True
    norm = strip_accents_lower(text)
    return any(tok in norm for tok in tokens)


async def fetch_inhire_job_detail(
    client: httpx.AsyncClient,
    *,
    tenant: str,
    job_id: str,
    career_page_id: str,
) -> dict[str, Any]:
    """Consulta detalhe JSON publico de uma vaga na API InHire."""
    resp = await client.get(
        f"{INHIRE_API_BASE}/{job_id}/careerPage/{career_page_id}",
        headers={"X-Tenant": tenant},
    )
    resp.raise_for_status()
    return dict(resp.json())


async def collect_inhire_jobs(
    *,
    search_terms: list[str],
    results_per_term: int = 10,
    work_model: WorkModel | None = None,
    tenants: list[str] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[CollectedJob]:
    """Coleta vagas publicas da API InHire usando lista configurada de tenants BR."""
    target_tenants = tenants if tenants is not None else settings.inhire_tenants
    tokens = _term_tokens(search_terms)
    max_total = max(1, results_per_term) * max(1, len(search_terms))
    semaphore = asyncio.Semaphore(5)
    collected: list[CollectedJob] = []
    seen_ids: set[str] = set()

    async with build_httpx_client(transport=transport) as client:
        for tenant in target_tenants:
            if len(collected) >= max_total:
                break
            try:
                list_resp = await client.get(INHIRE_API_BASE, headers={"X-Tenant": tenant})
                if list_resp.status_code >= 400:
                    continue
                payload = list_resp.json()
            except (httpx.HTTPError, ValueError):
                continue

            jobs_page = payload.get("jobsPage") or []
            candidate_summaries = [
                item
                for item in jobs_page
                if isinstance(item, dict)
                and (
                    _matches_search_tokens(str(item.get("displayName") or ""), tokens)
                    or _matches_search_tokens(
                        str(item.get("displayName") or ""), list(_INHIRE_TECH_HINTS)
                    )
                )
            ][:8]

            async def _hydrate_item(
                item: dict[str, Any], tenant_slug: str = tenant
            ) -> CollectedJob | None:
                job_id = str(item.get("jobId") or "").strip()
                career_page_id = str(item.get("careerPageId") or "").strip()
                if not job_id or job_id in seen_ids:
                    return None

                detail: dict[str, Any] = {}
                if career_page_id:
                    async with semaphore:
                        try:
                            detail = await fetch_inhire_job_detail(
                                client,
                                tenant=tenant_slug,
                                job_id=job_id,
                                career_page_id=career_page_id,
                            )
                        except (httpx.HTTPError, ValueError):
                            detail = {}

                title = str(detail.get("displayName") or item.get("displayName") or "").strip()
                if not title:
                    return None
                company = str(detail.get("tenantName") or tenant_slug.capitalize()).strip()
                location = str(detail.get("location") or item.get("location") or "").strip() or None
                description = (
                    clean_html_text(str(detail.get("description") or "")) or f"{title} - {company}"
                )
                wm = map_workplace_type(detail.get("workplaceType") or item.get("workplaceType"))
                if wm == WorkModel.UNSPECIFIED:
                    wm = infer_work_model(f"{title}\n{location or ''}\n{description}")

                return CollectedJob(
                    source=JobSource.INHIRE,
                    external_id=job_id,
                    title=title,
                    company_name=company,
                    location=location,
                    work_model=wm,
                    seniority=infer_seniority(title, description),
                    url=f"https://{tenant_slug}.inhire.app/vagas/{job_id}",
                    description_raw=description,
                    published_at=parse_utc_datetime(
                        detail.get("publishedAt") or detail.get("createdAt")
                    ),
                )

            hydrated = await asyncio.gather(*(_hydrate_item(item) for item in candidate_summaries))
            for job in hydrated:
                if job is None:
                    continue
                if tokens and not _matches_search_tokens(
                    f"{job.title}\n{job.description_raw}", tokens
                ):
                    continue
                if job.external_id:
                    if job.external_id in seen_ids:
                        continue
                    seen_ids.add(job.external_id)
                if work_model is None or job.work_model == work_model:
                    collected.append(job)
                if len(collected) >= max_total:
                    break

    return collected
