"""Importador deterministico (sem LLM) de curriculos PDF e DOCX."""

import asyncio
import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import docx
import pdfplumber
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.schemas.master_profile import (
    CertificationItem,
    EducationItem,
    ExperienceItem,
    MasterProfileCreate,
    MasterProfileImportPreview,
    ProjectItem,
    SkillsGroup,
)

SUPPORTED_EXTENSIONS = {".pdf", ".docx"}

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2}\)?[\s.-]?)\d{4,5}[\s.-]?\d{4}"
)
LINKEDIN_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9._%-]+/?", re.IGNORECASE
)
GITHUB_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9._-]+/?", re.IGNORECASE
)
URL_PATTERN = re.compile(r"https?://[^\s,;|]+", re.IGNORECASE)
LOCATION_PATTERN = re.compile(
    r"\b([A-ZÀ-Ú][A-Za-zÀ-ú\s]{2,35}[,\-/]\s*(?:AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|"
    r"MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO|Brasil|Brazil))\b"
)
DATE_RANGE_PATTERN = re.compile(
    r"((?:\d{1,2}/|(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez|"
    r"feb|apr|may|aug|sep|oct|dec)[a-z]*[\s./-]*)?(?:19|20)\d{2})"
    r"\s*(?:-|–|—|a|ate|até|to)\s*"
    r"(atual|atualidade|presente|present|current|"
    r"(?:\d{1,2}/|(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez|"
    r"feb|apr|may|aug|sep|oct|dec)[a-z]*[\s./-]*)?(?:19|20)\d{2})",
    re.IGNORECASE,
)
YEAR_PATTERN = re.compile(r"\b(?:19|20)\d{2}\b")
BULLET_PREFIX_PATTERN = re.compile(r"^(?:[•\-\*▪◦–—]+|\d+[.)])\s+")

SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": (
        "resumo",
        "resumo profissional",
        "sobre",
        "sobre mim",
        "perfil",
        "perfil profissional",
        "objetivo",
        "summary",
        "professional summary",
        "about",
    ),
    "experiences": (
        "experiencia",
        "experiencias",
        "experiencia profissional",
        "experiencias profissionais",
        "historico profissional",
        "experience",
        "work experience",
        "professional experience",
    ),
    "education": (
        "formacao",
        "formacao academica",
        "educacao",
        "escolaridade",
        "education",
        "academic background",
    ),
    "skills": (
        "habilidades",
        "competencias",
        "competencias tecnicas",
        "habilidades tecnicas",
        "tecnologias",
        "conhecimentos",
        "stack",
        "skills",
        "technical skills",
        "ferramentas",
    ),
    "projects": (
        "projetos",
        "projetos relevantes",
        "projetos pessoais",
        "projects",
    ),
    "certifications": (
        "certificacoes",
        "certificados",
        "cursos",
        "cursos e certificacoes",
        "certifications",
        "licenses",
    ),
    "languages_spoken": ("idiomas", "linguas", "languages"),
}

TECH_BUCKETS: dict[str, tuple[str, ...]] = {
    "languages": (
        "Python",
        "TypeScript",
        "JavaScript",
        "SQL",
        "Go",
        "Java",
        "C#",
        "Rust",
        "Scala",
        "R",
        "Bash",
    ),
    "frameworks": (
        "FastAPI",
        "Django",
        "Flask",
        "SQLAlchemy",
        "Pydantic",
        "React",
        "Next.js",
        "Node.js",
        "NestJS",
        "Spring Boot",
        "Pandas",
        "Polars",
        "PySpark",
        "dbt",
        "Airflow",
        "Prefect",
        "Tailwind CSS",
    ),
    "databases": (
        "PostgreSQL",
        "MySQL",
        "SQLite",
        "MongoDB",
        "Redis",
        "BigQuery",
        "Snowflake",
        "Redshift",
        "DuckDB",
        "ClickHouse",
        "Oracle",
        "SQL Server",
    ),
    "devops": (
        "Docker",
        "Kubernetes",
        "AWS",
        "GCP",
        "Azure",
        "Terraform",
        "GitHub Actions",
        "CI/CD",
        "Linux",
        "Nginx",
    ),
    "tools": (
        "Git",
        "Alembic",
        "Pytest",
        "Kafka",
        "RabbitMQ",
        "Power BI",
        "Looker",
        "Grafana",
        "Prometheus",
        "Playwright",
        "Vite",
    ),
    "soft_skills": (
        "Comunicacao",
        "Lideranca",
        "Resolucao de Problemas",
        "Trabalho em Equipe",
        "Mentoria",
    ),
}


@dataclass(frozen=True)
class ParsedContacts:
    """Informacoes basicas identificadas no cabecalho do curriculo."""

    full_name: str
    email: str
    phone: str
    location: str
    linkedin_url: str | None
    github_url: str | None
    portfolio_url: str | None


def _strip_accents_lower(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    without_accents = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9\s]", " ", without_accents.lower()).strip()


def _build_tech_matchers() -> dict[str, tuple[tuple[str, str, re.Pattern[str] | None], ...]]:
    compiled: dict[str, tuple[tuple[str, str, re.Pattern[str] | None], ...]] = {}
    for bucket, candidates in TECH_BUCKETS.items():
        entries: list[tuple[str, str, re.Pattern[str] | None]] = []
        for skill in candidates:
            needle = skill.lower()
            if needle in {"c#", "r"}:
                pattern = re.compile(rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])")
                entries.append((skill, "raw", pattern))
            elif needle in {"ci/cd", "node.js", "next.js"}:
                entries.append((skill, "substring", None))
            else:
                norm_needle = _strip_accents_lower(skill)
                pattern = re.compile(rf"\b{re.escape(norm_needle)}\b")
                entries.append((skill, "norm", pattern))
        compiled[bucket] = tuple(entries)
    return compiled


_COMPILED_TECH_MATCHERS = _build_tech_matchers()


def _extract_text_from_pdf(raw_bytes: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
            pages = [(page.extract_text() or "").strip() for page in pdf.pages]
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Nao foi possivel ler o PDF enviado. "
                "Verifique se o arquivo nao esta corrompido ou protegido por senha."
            ),
        ) from exc

    text = "\n".join(page for page in pages if page)
    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "O PDF enviado nao possui texto selecionavel (possivelmente e uma imagem "
                "digitalizada). Exporte um PDF com texto ou envie em DOCX."
            ),
        )
    return text


def _extract_text_from_docx(raw_bytes: bytes) -> str:
    try:
        document = docx.Document(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Nao foi possivel ler o arquivo DOCX enviado. Verifique se esta integro.",
        ) from exc

    lines: list[str] = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            row_values = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_values:
                lines.append(" | ".join(dict.fromkeys(row_values)))

    text = "\n".join(lines)
    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="O arquivo DOCX enviado esta vazio.",
        )
    return text


def _detect_section(line: str) -> str | None:
    cleaned = _strip_accents_lower(line)
    if not cleaned or len(cleaned) > 45:
        return None
    for section_key, aliases in SECTION_ALIASES.items():
        if cleaned in aliases:
            return section_key
    return None


def _extract_contacts(lines: list[str], full_text: str, warnings: list[str]) -> ParsedContacts:
    email_match = EMAIL_PATTERN.search(full_text)
    if email_match:
        email = email_match.group(0).lower()
    else:
        email = "revisar@email.com"
        warnings.append("E-mail nao identificado automaticamente; revise antes de salvar.")

    phone_match = PHONE_PATTERN.search(full_text)
    if phone_match:
        phone = phone_match.group(0).strip()
    else:
        phone = "A preencher"
        warnings.append("Telefone nao identificado automaticamente; revise antes de salvar.")

    linkedin_match = LINKEDIN_PATTERN.search(full_text)
    linkedin_url = linkedin_match.group(0) if linkedin_match else None

    github_match = GITHUB_PATTERN.search(full_text)
    github_url = github_match.group(0) if github_match else None

    portfolio_url: str | None = None
    for match in URL_PATTERN.findall(full_text):
        lowered = match.lower()
        if "linkedin.com" not in lowered and "github.com" not in lowered:
            portfolio_url = match.rstrip(".,)")
            break

    location_match = LOCATION_PATTERN.search(full_text)
    if location_match:
        location = location_match.group(1).strip()
    else:
        location = "Brasil"
        warnings.append(
            "Cidade/UF nao identificada com precisao; revise o campo Localizacao."
        )

    full_name = ""
    skip_words = {"curriculo", "curriculum", "curriculum vitae", "cv", "resume"}
    for line in lines[:8]:
        normalized = _strip_accents_lower(line)
        if not line or normalized in skip_words:
            continue
        if (
            EMAIL_PATTERN.search(line)
            or PHONE_PATTERN.search(line)
            or "linkedin.com" in line.lower()
            or "github.com" in line.lower()
            or _detect_section(line) is not None
        ):
            continue
        if 2 <= len(line.split()) <= 6 and len(line) <= 80:
            full_name = line.strip()
            break

    if not full_name:
        full_name = "Nome a revisar"
        warnings.append("Nome completo nao identificado no cabecalho; revise antes de salvar.")

    return ParsedContacts(
        full_name=full_name,
        email=email,
        phone=phone,
        location=location,
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_url=portfolio_url,
    )


def _match_skills_from_text(text: str, extra_tokens: list[str] | None = None) -> SkillsGroup:
    lowered_text = f" {_strip_accents_lower(text)} "
    raw_lower = f" {text.lower()} "

    matched: dict[str, list[str]] = {bucket: [] for bucket in TECH_BUCKETS}
    for bucket, matchers in _COMPILED_TECH_MATCHERS.items():
        for skill, mode, pattern in matchers:
            if mode == "raw" and pattern is not None:
                if pattern.search(raw_lower):
                    matched[bucket].append(skill)
            elif mode == "substring":
                if skill.lower() in raw_lower:
                    matched[bucket].append(skill)
            elif pattern is not None and pattern.search(lowered_text):
                matched[bucket].append(skill)

    if extra_tokens:
        known_lower = {
            item.lower()
            for bucket_items in matched.values()
            for item in bucket_items
        }
        for token in extra_tokens:
            clean_token = token.strip()
            if (
                2 <= len(clean_token) <= 35
                and clean_token.lower() not in known_lower
                and not YEAR_PATTERN.search(clean_token)
            ):
                matched["tools"].append(clean_token)
                known_lower.add(clean_token.lower())

    return SkillsGroup(**matched)


def _split_role_and_company(header_line: str) -> tuple[str, str]:
    cleaned = DATE_RANGE_PATTERN.sub("", header_line).strip(" |–—-,()")
    for separator in (" | ", " — ", " – ", " - ", " @ ", " na ", " at "):
        if separator in cleaned:
            left, right = [part.strip() for part in cleaned.split(separator, 1)]
            if left and right:
                return left, right
    return (cleaned or "Cargo a revisar"), "Empresa a revisar"


def _parse_experiences(lines: list[str]) -> list[ExperienceItem]:
    if not lines:
        return []

    items: list[ExperienceItem] = []
    current_header: str | None = None
    current_dates: tuple[str, str | None, bool] = ("Periodo a revisar", None, False)
    current_bullets: list[str] = []

    def flush_current() -> None:
        nonlocal current_header, current_dates, current_bullets
        if current_header is None:
            return
        role, company = _split_role_and_company(current_header)
        block_text = " ".join([current_header, *current_bullets])
        skills_found = _match_skills_from_text(block_text)
        techs = (
            skills_found.languages
            + skills_found.frameworks
            + skills_found.databases
            + skills_found.devops
            + skills_found.tools
        )
        items.append(
            ExperienceItem(
                company=company,
                role=role,
                start_date=current_dates[0],
                end_date=current_dates[1],
                is_current=current_dates[2],
                technologies=techs,
                bullets=current_bullets,
            )
        )
        current_header = None
        current_dates = ("Periodo a revisar", None, False)
        current_bullets = []

    for line in lines:
        is_bullet = bool(BULLET_PREFIX_PATTERN.match(line))
        date_match = DATE_RANGE_PATTERN.search(line)
        looks_like_header = (
            not is_bullet
            and (
                date_match is not None
                or (" | " in line and len(line) <= 120)
                or (" - " in line and len(line) <= 100 and not current_header)
            )
        )

        if looks_like_header:
            flush_current()
            current_header = line
            if date_match:
                start_dt = date_match.group(1).strip()
                end_raw = date_match.group(2).strip()
                is_curr = _strip_accents_lower(end_raw) in {
                    "atual",
                    "atualidade",
                    "presente",
                    "present",
                    "current",
                }
                current_dates = (start_dt, None if is_curr else end_raw, is_curr)
        else:
            cleaned_line = BULLET_PREFIX_PATTERN.sub("", line).strip()
            if cleaned_line:
                if current_header is None:
                    current_header = cleaned_line
                else:
                    current_bullets.append(cleaned_line)

    flush_current()
    return items


def _parse_education(lines: list[str]) -> list[EducationItem]:
    items: list[EducationItem] = []
    for line in lines:
        cleaned = BULLET_PREFIX_PATTERN.sub("", line).strip()
        if not cleaned:
            continue
        date_match = DATE_RANGE_PATTERN.search(cleaned)
        start_dt = date_match.group(1).strip() if date_match else None
        end_dt = date_match.group(2).strip() if date_match else None
        body = DATE_RANGE_PATTERN.sub("", cleaned).strip(" |–—-,")
        parts = [p.strip() for p in re.split(r"\s*[|\-–—]\s*", body) if p.strip()]
        if len(parts) >= 2:
            degree = parts[0]
            institution = parts[1]
            field = parts[2] if len(parts) > 2 else ""
        else:
            degree = body
            institution = "Instituicao a revisar"
            field = ""
        items.append(
            EducationItem(
                institution=institution,
                degree=degree,
                field=field,
                start_date=start_dt,
                end_date=end_dt,
            )
        )
    return items


def _parse_projects(lines: list[str]) -> list[ProjectItem]:
    items: list[ProjectItem] = []
    for line in lines:
        cleaned = BULLET_PREFIX_PATTERN.sub("", line).strip()
        if not cleaned:
            continue
        url_match = URL_PATTERN.search(cleaned)
        url = url_match.group(0).rstrip(".,)") if url_match else None
        body = URL_PATTERN.sub("", cleaned).strip(" |–—-,")
        if ":" in body:
            name, description = [part.strip() for part in body.split(":", 1)]
        elif " - " in body:
            name, description = [part.strip() for part in body.split(" - ", 1)]
        else:
            name, description = body[:120], body
        skills_found = _match_skills_from_text(cleaned)
        techs = (
            skills_found.languages
            + skills_found.frameworks
            + skills_found.databases
            + skills_found.devops
        )
        items.append(
            ProjectItem(
                name=name or "Projeto",
                url=url,
                technologies=techs,
                description=description,
                highlights=[],
            )
        )
    return items


def _parse_certifications(lines: list[str]) -> list[CertificationItem]:
    items: list[CertificationItem] = []
    for line in lines:
        cleaned = BULLET_PREFIX_PATTERN.sub("", line).strip()
        if not cleaned:
            continue
        year_match = YEAR_PATTERN.search(cleaned)
        issue_date = year_match.group(0) if year_match else None
        body = YEAR_PATTERN.sub("", cleaned).strip(" |–—-,()")
        parts = [p.strip() for p in re.split(r"\s*[|\-–—]\s*", body) if p.strip()]
        name = parts[0] if parts else cleaned
        issuer = parts[1] if len(parts) > 1 else ""
        items.append(
            CertificationItem(
                name=name,
                issuer=issuer,
                issue_date=issue_date,
            )
        )
    return items


def parse_resume_text(
    raw_text: str,
    profile_name: str = "Importado",
) -> MasterProfileImportPreview:
    """Converte texto extraido de CV em um rascunho deterministico para revisao humana."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    warnings: list[str] = []

    contacts = _extract_contacts(lines, raw_text, warnings)

    sections: dict[str, list[str]] = {key: [] for key in SECTION_ALIASES}
    current_section: str | None = None
    detected_sections: list[str] = []

    for line in lines:
        section_hit = _detect_section(line)
        if section_hit is not None:
            current_section = section_hit
            if section_hit not in detected_sections:
                detected_sections.append(section_hit)
            continue
        if current_section is not None:
            sections[current_section].append(line)

    base_summary = " ".join(sections["summary"]).strip()
    experiences = _parse_experiences(sections["experiences"])
    education = _parse_education(sections["education"])
    projects = _parse_projects(sections["projects"])
    certifications = _parse_certifications(sections["certifications"])

    extra_skill_tokens: list[str] = []
    if sections["skills"]:
        for line in sections["skills"]:
            stripped = BULLET_PREFIX_PATTERN.sub("", line)
            for chunk in re.split(r"[,;|/]+", stripped):
                candidate = chunk.strip()
                if ":" in candidate:
                    candidate = candidate.split(":", 1)[1].strip()
                if candidate and len(candidate.split()) <= 3:
                    extra_skill_tokens.append(candidate)

    skills = _match_skills_from_text(raw_text, extra_skill_tokens)
    if sections["languages_spoken"]:
        spoken = [
            BULLET_PREFIX_PATTERN.sub("", line).strip()
            for line in sections["languages_spoken"]
            if line.strip()
        ]
        skills = skills.model_copy(update={"languages_spoken": spoken})

    if not experiences:
        warnings.append(
            "Nenhuma experiencia estruturada foi detectada; preencha ou ajuste manualmente."
        )
    if not education:
        warnings.append(
            "Formacao academica nao identificada automaticamente; revise se necessario."
        )

    draft = MasterProfileCreate(
        profile_name=profile_name.strip() or "Importado",
        target_role=None,
        is_default=False,
        full_name=contacts.full_name,
        email=contacts.email,
        phone=contacts.phone,
        location=contacts.location,
        linkedin_url=contacts.linkedin_url,
        github_url=contacts.github_url,
        portfolio_url=contacts.portfolio_url,
        base_summary=base_summary,
        experiences=experiences,
        education=education,
        skills=skills,
        projects=projects,
        certifications=certifications,
    )

    return MasterProfileImportPreview(
        profile_draft=draft,
        raw_text_preview=raw_text[:4000],
        warnings=warnings,
        detected_sections=detected_sections,
    )


def _extract_and_parse_resume_sync(
    raw_bytes: bytes,
    *,
    extension: str,
    profile_name: str,
) -> MasterProfileImportPreview:
    if extension == ".pdf":
        extracted_text = _extract_text_from_pdf(raw_bytes)
    else:
        extracted_text = _extract_text_from_docx(raw_bytes)
    return parse_resume_text(extracted_text, profile_name=profile_name)


async def import_resume_file(
    upload: UploadFile,
    profile_name: str = "Importado",
) -> MasterProfileImportPreview:
    """Valida upload PDF/DOCX, extrai texto e devolve rascunho estruturado."""
    filename = upload.filename or ""
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato nao suportado. Envie um curriculo em PDF (.pdf) ou Word (.docx).",
        )

    max_bytes = settings.max_resume_upload_bytes
    if upload.size is not None and upload.size > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="O arquivo excede o limite maximo de 5 MB.",
        )

    chunks: list[bytes] = []
    total_size = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="O arquivo excede o limite maximo de 5 MB.",
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O arquivo enviado esta vazio.",
        )

    return await asyncio.to_thread(
        _extract_and_parse_resume_sync,
        raw_bytes,
        extension=extension,
        profile_name=profile_name,
    )
