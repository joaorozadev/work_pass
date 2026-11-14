"""Extrator universal de vaga por URL publica ou texto bruto colado."""

from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import re
import socket
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException, status

from app.models.enums import JobSource, WorkModel
from app.schemas.job_posting import JobManualCaptureRequest
from app.services.ats_scorer import infer_seniority, infer_work_model
from app.services.collectors.base import (
    CollectedJob,
    build_httpx_client,
    clean_html_text,
    map_workplace_type,
    parse_utc_datetime,
)
from app.services.collectors.br_portals_collector import (
    fetch_inhire_job_detail,
    parse_programathor_detail,
    parse_vagas_detail,
)
from app.services.collectors.deduplicator import canonicalize_url
from app.services.collectors.gupy_collector import parse_gupy_next_data_from_html


def detect_source_from_url(url: str | None) -> JobSource:
    """Identifica o portal de origem a partir do hostname da URL."""
    if not url:
        return JobSource.MANUAL_URL
    host = urlparse(url).netloc.lower()
    if "gupy.io" in host:
        return JobSource.GUPY
    if "inhire.app" in host:
        return JobSource.INHIRE
    if "programathor.com.br" in host:
        return JobSource.PROGRAMATHOR
    if "vagas.com.br" in host:
        return JobSource.VAGAS_COM
    if "linkedin.com" in host:
        return JobSource.LINKEDIN
    if "indeed." in host:
        return JobSource.INDEED
    if "glassdoor." in host:
        return JobSource.GLASSDOOR
    return JobSource.MANUAL_URL


def _extract_json_ld_job_posting(soup: BeautifulSoup) -> dict[str, Any] | None:
    """Procura objeto Schema.org JobPosting em scripts JSON-LD."""
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw or not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        candidates: list[Any] = []
        if isinstance(data, list):
            candidates.extend(data)
        elif isinstance(data, dict):
            if isinstance(data.get("@graph"), list):
                candidates.extend(data["@graph"])
            else:
                candidates.append(data)

        for item in candidates:
            if not isinstance(item, dict):
                continue
            item_type = item.get("@type")
            types = item_type if isinstance(item_type, list) else [item_type]
            if any(str(t).lower() == "jobposting" for t in types if t):
                return item
    return None


def _extract_meta_content(soup: BeautifulSoup, attr: str, value: str) -> str:
    tag = soup.find("meta", attrs={attr: value})
    if tag and tag.get("content"):
        return str(tag["content"]).strip()
    return ""


def _parse_raw_text_heuristics(raw_text: str) -> tuple[str, str, str | None]:
    """Extrai titulo, empresa e localidade provaveis de texto colado manualmente."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    title = "Vaga Capturada Manualmente"
    company = "Empresa Nao Informada"
    location: str | None = None

    for line in lines[:8]:
        match_company = re.match(r"^(?:empresa|company|organizacao)\s*[:\-]\s*(.+)$", line, re.I)
        if match_company:
            company = match_company.group(1).strip()
            continue
        match_title = re.match(r"^(?:vaga|cargo|titulo|title|role)\s*[:\-]\s*(.+)$", line, re.I)
        if match_title:
            title = match_title.group(1).strip()
            continue
        match_loc = re.match(r"^(?:local|localizacao|location|cidade)\s*[:\-]\s*(.+)$", line, re.I)
        if match_loc:
            location = match_loc.group(1).strip()
            continue

    if title == "Vaga Capturada Manualmente" and lines:
        first = re.sub(r"^(?:vaga|cargo|titulo)\s*[:\-]\s*", "", lines[0], flags=re.I).strip()
        if 3 <= len(first) <= 140:
            title = first
        if company == "Empresa Nao Informada" and len(lines) >= 2:
            second = lines[1].strip()
            if 2 <= len(second) <= 80 and ":" not in second:
                company = second

    return title[:255], company[:255], location[:200] if location else None


def _extract_from_html_document(html_text: str, url: str) -> CollectedJob:
    """Extrai dados estruturados da vaga a partir do HTML da pagina."""
    source = detect_source_from_url(url)
    soup = BeautifulSoup(html_text, "html.parser")

    # 1. Tentativa especializada para Gupy __NEXT_DATA__
    if source == JobSource.GUPY:
        try:
            next_data = parse_gupy_next_data_from_html(html_text)
            job_data = next_data.get("props", {}).get("pageProps", {}).get("job") or next_data.get(
                "props", {}
            ).get("pageProps", {}).get("jobPosting")
            if isinstance(job_data, dict) and job_data.get("name"):
                city = str(job_data.get("city") or "").strip()
                state = str(job_data.get("state") or "").strip()
                loc = ", ".join(p for p in (city, state) if p) or None
                desc = clean_html_text(str(job_data.get("description") or ""))
                wm = map_workplace_type(job_data.get("workplaceType"))
                title = str(job_data.get("name")).strip()
                if wm == WorkModel.UNSPECIFIED:
                    wm = infer_work_model(f"{title}\n{loc or ''}\n{desc}")
                return CollectedJob(
                    source=JobSource.GUPY,
                    external_id=str(job_data.get("id") or "") or None,
                    title=title,
                    company_name=str(job_data.get("careerPageName") or "Empresa via Gupy"),
                    location=loc,
                    work_model=wm,
                    seniority=infer_seniority(title, desc),
                    url=canonicalize_url(url),
                    description_raw=desc or title,
                    published_at=parse_utc_datetime(job_data.get("publishedDate")),
                )
        except (ValueError, json.JSONDecodeError):
            pass

    # 2. Schema.org JSON-LD JobPosting
    json_ld = _extract_json_ld_job_posting(soup)
    if json_ld:
        title = str(json_ld.get("title") or "").strip()
        org = json_ld.get("hiringOrganization")
        company = (
            str(org.get("name") or "").strip() if isinstance(org, dict) else str(org or "").strip()
        )
        desc = clean_html_text(str(json_ld.get("description") or ""))
        loc = None
        job_loc = json_ld.get("jobLocation")
        if isinstance(job_loc, list) and job_loc:
            job_loc = job_loc[0]
        if isinstance(job_loc, dict):
            addr = job_loc.get("address") or {}
            if isinstance(addr, dict):
                parts = [addr.get("addressLocality"), addr.get("addressRegion")]
                loc = ", ".join(str(p).strip() for p in parts if p) or None
        wm_raw = str(json_ld.get("jobLocationType") or "")
        wm = (
            WorkModel.REMOTE
            if "telecommute" in wm_raw.lower()
            else infer_work_model(f"{title}\n{loc or ''}\n{desc}")
        )
        if title and desc:
            return CollectedJob(
                source=source,
                title=title,
                company_name=company or "Empresa Confidencial",
                location=loc,
                work_model=wm,
                seniority=infer_seniority(title, desc),
                url=canonicalize_url(url),
                description_raw=desc,
                published_at=parse_utc_datetime(json_ld.get("datePosted")),
            )

    # 3. Parsers especificos ou fallback OpenGraph + texto principal
    h1 = soup.find("h1")
    og_title = _extract_meta_content(soup, "property", "og:title")
    page_title = clean_html_text(soup.title.get_text(" ", strip=True)) if soup.title else ""
    raw_title = clean_html_text(h1.get_text(" ", strip=True)) if h1 else (og_title or page_title)
    title = raw_title.split("|")[0].split(" - ")[0].strip() or "Vaga Capturada por Link"

    og_site = _extract_meta_content(soup, "property", "og:site_name")
    company = og_site or urlparse(url).netloc.replace("www.", "")

    if source == JobSource.PROGRAMATHOR:
        desc = parse_programathor_detail(html_text)
    elif source == JobSource.VAGAS_COM:
        desc = parse_vagas_detail(html_text)
    else:
        main_node = soup.find("main") or soup.find("article") or soup.body
        desc = clean_html_text(str(main_node)) if main_node else ""
        if len(desc) < 80:
            desc = _extract_meta_content(soup, "property", "og:description") or desc

    if len(desc) > 16000:
        desc = desc[:16000].strip()

    wm = infer_work_model(f"{title}\n{desc}")
    return CollectedJob(
        source=source,
        title=title[:255],
        company_name=company[:255],
        location=None,
        work_model=wm,
        seniority=infer_seniority(title, desc),
        url=canonicalize_url(url),
        description_raw=desc or title,
    )


async def _try_extract_inhire_from_url(
    client: httpx.AsyncClient,
    url: str,
) -> CollectedJob | None:
    """Tenta resolver links *.inhire.app diretamente via API publica da InHire."""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if not host.endswith(".inhire.app"):
        return None
    tenant = host.split(".")[0]
    id_match = re.search(r"/vagas/([A-Za-z0-9_-]{4,})", parsed.path)
    if not id_match:
        return None
    job_id = id_match.group(1)

    list_resp = await client.get(
        "https://api.inhire.app/job-posts/public/pages",
        headers={"X-Tenant": tenant},
    )
    if list_resp.status_code != 200:
        return None
    items = list_resp.json().get("jobsPage") or []
    match_item = next((i for i in items if str(i.get("jobId")) == job_id), None)
    if not match_item or not match_item.get("careerPageId"):
        return None

    detail = await fetch_inhire_job_detail(
        client,
        tenant=tenant,
        job_id=job_id,
        career_page_id=str(match_item["careerPageId"]),
    )
    title = str(detail.get("displayName") or match_item.get("displayName") or "").strip()
    if not title:
        return None
    company = str(detail.get("tenantName") or tenant.capitalize()).strip()
    description = clean_html_text(str(detail.get("description") or "")) or title
    location = str(detail.get("location") or match_item.get("location") or "").strip() or None
    wm = map_workplace_type(detail.get("workplaceType") or match_item.get("workplaceType"))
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
        url=canonicalize_url(url),
        description_raw=description,
        published_at=parse_utc_datetime(detail.get("publishedAt") or detail.get("createdAt")),
    )


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


async def _validate_public_http_url(url: str, *, resolve_dns: bool) -> None:
    """Bloqueia esquemas inseguros e enderecos locais/privados (protecao anti-SSRF)."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").strip().lower()
    if scheme not in {"http", "https"} or not host:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="URL invalida. Informe um link publico com http:// ou https://.",
        )

    if host in {"localhost", "ip6-localhost", "metadata.google.internal"} or host.endswith(
        (".local", ".internal", ".localhost")
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="URL bloqueada por seguranca: enderecos locais ou internos nao sao permitidos.",
        )

    try:
        ip_literal = ipaddress.ip_address(host)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_forbidden_ip(ip_literal):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="URL bloqueada por seguranca: IPs privados ou loopback nao sao permitidos.",
            )
        return

    if not resolve_dns:
        return

    try:
        addr_info = await asyncio.to_thread(
            socket.getaddrinfo,
            host,
            None,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror:
        return

    for entry in addr_info:
        sockaddr = entry[4]
        if not sockaddr:
            continue
        raw_ip = str(sockaddr[0]).split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if _is_forbidden_ip(resolved_ip):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "URL bloqueada por seguranca: o destino aponta para rede privada ou local."
                ),
            )


async def capture_manual_job(
    payload: JobManualCaptureRequest,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> CollectedJob:
    """Captura vaga manualmente a partir de URL publica e/ou texto bruto."""
    raw_text_clean = (payload.raw_text or "").strip()
    url_clean = (payload.url or "").strip()
    captured: CollectedJob | None = None

    if url_clean:
        resolve_dns = transport is None
        await _validate_public_http_url(url_clean, resolve_dns=resolve_dns)

        async def _ssrf_request_hook(request: httpx.Request) -> None:
            await _validate_public_http_url(str(request.url), resolve_dns=resolve_dns)

        async with build_httpx_client(transport=transport) as client:
            client.event_hooks["request"].append(_ssrf_request_hook)
            try:
                inhire_job = await _try_extract_inhire_from_url(client, url_clean)
                if inhire_job is not None:
                    captured = inhire_job
                else:
                    resp = await client.get(url_clean)
                    resp.raise_for_status()
                    captured = await asyncio.to_thread(
                        _extract_from_html_document,
                        resp.text,
                        url_clean,
                    )
            except (httpx.HTTPError, ValueError) as exc:
                if not raw_text_clean:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail=(
                            "Nao foi possivel extrair a vaga automaticamente pela URL "
                            "(portal pode exigir login ou bloquear leitura). "
                            "Cole a descricao da vaga no campo de texto para capturar mesmo assim."
                        ),
                    ) from exc

    if captured is None:
        inferred_title, inferred_company, inferred_loc = _parse_raw_text_heuristics(raw_text_clean)
        canonical_url = canonicalize_url(url_clean) if url_clean else ""
        if not canonical_url:
            text_digest = hashlib.sha256(raw_text_clean.encode("utf-8")).hexdigest()[:16]
            canonical_url = f"manual://{text_digest}"
        source = detect_source_from_url(url_clean) if url_clean else JobSource.MANUAL_URL
        wm = infer_work_model(f"{inferred_title}\n{inferred_loc or ''}\n{raw_text_clean}")
        captured = CollectedJob(
            source=source,
            title=inferred_title,
            company_name=inferred_company,
            location=inferred_loc,
            work_model=wm,
            seniority=infer_seniority(inferred_title, raw_text_clean),
            url=canonical_url,
            description_raw=raw_text_clean,
        )

    # Aplica overrides explicitos e complemento de texto do usuario
    if payload.title:
        captured.title = payload.title.strip()
    if payload.company_name:
        captured.company_name = payload.company_name.strip()
    if payload.location:
        captured.location = payload.location.strip()
    if raw_text_clean and len(raw_text_clean) >= len(captured.description_raw):
        captured.description_raw = raw_text_clean
    if payload.work_model is not None:
        captured.work_model = payload.work_model
    elif captured.work_model == WorkModel.UNSPECIFIED:
        captured.work_model = infer_work_model(
            f"{captured.title}\n{captured.location or ''}\n{captured.description_raw}"
        )

    captured.seniority = captured.seniority or infer_seniority(
        captured.title, captured.description_raw
    )
    return captured
