"""Motor deterministico de Score ATS e extracao local de requisitos (custo zero, zero LLM)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from app.models.enums import WorkModel
from app.models.master_profile import MasterProfile
from app.services.collectors.deduplicator import strip_accents_lower


@dataclass(frozen=True)
class SkillSpec:
    """Especificacao canonica de uma habilidade tecnica e seus sinonimos."""

    canonical: str
    aliases: tuple[str, ...]
    category: str = "general"


SKILL_SPECS: tuple[SkillSpec, ...] = (
    # Linguagens
    SkillSpec("Python", ("python", "python 3", "python3"), "backend"),
    SkillSpec("SQL", ("sql", "consultas sql", "sql avancado", "t-sql", "pl/sql"), "data"),
    SkillSpec("TypeScript", ("typescript",), "backend"),
    SkillSpec("JavaScript", ("javascript", "ecmascript", "es6"), "backend"),
    SkillSpec("Java", ("java",), "backend"),
    SkillSpec("Go", ("golang", "linguagem go", "backend go", "desenvolvedor go"), "backend"),
    SkillSpec("C#", ("c#", "csharp"), "backend"),
    SkillSpec(".NET", (".net", "dotnet", "asp.net"), "backend"),
    SkillSpec("Node.js", ("node.js", "nodejs", "node js"), "backend"),
    SkillSpec("Scala", ("scala",), "data"),
    SkillSpec("Rust", ("rust",), "backend"),
    SkillSpec("Ruby", ("ruby", "ruby on rails", "rails"), "backend"),
    SkillSpec("PHP", ("php", "laravel"), "backend"),
    # Frameworks Backend e Frontend
    SkillSpec("FastAPI", ("fastapi", "fast api"), "backend"),
    SkillSpec("Django", ("django", "django rest", "drf"), "backend"),
    SkillSpec("Flask", ("flask",), "backend"),
    SkillSpec("SQLAlchemy", ("sqlalchemy", "alembic"), "backend"),
    SkillSpec("Pydantic", ("pydantic",), "backend"),
    SkillSpec("AsyncIO", ("asyncio", "async/await", "programacao assincrona"), "backend"),
    SkillSpec("Celery", ("celery",), "backend"),
    SkillSpec("Spring Boot", ("spring boot", "springboot", "spring framework"), "backend"),
    SkillSpec("NestJS", ("nestjs", "nest.js"), "backend"),
    SkillSpec("React", ("react", "reactjs", "react.js"), "frontend"),
    SkillSpec("Next.js", ("next.js", "nextjs"), "frontend"),
    # APIs e Arquitetura
    SkillSpec(
        "REST API",
        ("rest api", "api rest", "apis rest", "restful", "apis restful"),
        "backend",
    ),
    SkillSpec("GraphQL", ("graphql",), "backend"),
    SkillSpec("gRPC", ("grpc",), "backend"),
    SkillSpec(
        "Microsservicos",
        ("microsservicos", "microservicos", "microservices", "arquitetura de microsservicos"),
        "backend",
    ),
    SkillSpec("SOLID", ("solid", "principios solid"), "backend"),
    SkillSpec(
        "Clean Architecture",
        ("clean architecture", "arquitetura limpa", "hexagonal", "ddd", "domain-driven design"),
        "backend",
    ),
    SkillSpec("Pytest", ("pytest",), "backend"),
    SkillSpec(
        "Testes Automatizados",
        ("testes automatizados", "testes unitarios", "unit testing", "unit tests", "tdd", "jest"),
        "backend",
    ),
    # Bancos de Dados e Mensageria
    SkillSpec("PostgreSQL", ("postgresql", "postgres", "pgvector"), "database"),
    SkillSpec("MySQL", ("mysql",), "database"),
    SkillSpec("SQL Server", ("sql server", "mssql"), "database"),
    SkillSpec("Oracle", ("oracle db", "oracle database"), "database"),
    SkillSpec("MongoDB", ("mongodb", "mongo"), "database"),
    SkillSpec("Redis", ("redis",), "database"),
    SkillSpec("Elasticsearch", ("elasticsearch", "opensearch"), "database"),
    SkillSpec("DynamoDB", ("dynamodb",), "database"),
    SkillSpec("Kafka", ("kafka", "apache kafka"), "data"),
    SkillSpec("RabbitMQ", ("rabbitmq", "amqp"), "backend"),
    # Engenharia de Dados & Analytics
    SkillSpec("Pandas", ("pandas",), "data"),
    SkillSpec("Polars", ("polars",), "data"),
    SkillSpec("NumPy", ("numpy",), "data"),
    SkillSpec("PySpark", ("pyspark",), "data"),
    SkillSpec("Apache Spark", ("spark", "apache spark"), "data"),
    SkillSpec("Databricks", ("databricks", "delta lake", "unity catalog"), "data"),
    SkillSpec("Snowflake", ("snowflake",), "data"),
    SkillSpec("BigQuery", ("bigquery", "google bigquery"), "data"),
    SkillSpec("Redshift", ("redshift", "amazon redshift"), "data"),
    SkillSpec("dbt", ("dbt", "dbt core", "dbt cloud"), "data"),
    SkillSpec("Apache Airflow", ("airflow", "apache airflow"), "data"),
    SkillSpec("Dagster", ("dagster",), "data"),
    SkillSpec("Prefect", ("prefect",), "data"),
    SkillSpec(
        "ETL/ELT",
        (
            "etl",
            "elt",
            "etl/elt",
            "pipelines de dados",
            "pipeline de dados",
            "data pipelines",
            "ingestao de dados",
        ),
        "data",
    ),
    SkillSpec(
        "Data Warehouse",
        ("data warehouse", "dw", "modelagem dimensional", "star schema", "kimball"),
        "data",
    ),
    SkillSpec(
        "Data Lake",
        ("data lake", "lakehouse", "data lakehouse", "apache iceberg", "iceberg", "parquet"),
        "data",
    ),
    SkillSpec("Power BI", ("power bi", "powerbi", "dax"), "data"),
    SkillSpec("Looker", ("looker", "looker studio"), "data"),
    SkillSpec("Metabase", ("metabase",), "data"),
    SkillSpec("Tableau", ("tableau",), "data"),
    SkillSpec(
        "Machine Learning",
        ("machine learning", "scikit-learn", "sklearn", "pytorch", "tensorflow"),
        "data",
    ),
    SkillSpec(
        "LLM/RAG", ("llm", "llms", "langchain", "rag", "ia generativa", "generative ai"), "data"
    ),
    # Cloud, Containers e Observabilidade
    SkillSpec("Docker", ("docker", "docker compose", "containers", "containerizacao"), "infra"),
    SkillSpec("Kubernetes", ("kubernetes", "k8s", "helm"), "infra"),
    SkillSpec("Terraform", ("terraform", "iac", "infraestrutura como codigo"), "infra"),
    SkillSpec(
        "AWS",
        (
            "aws",
            "amazon web services",
            "ec2",
            "s3",
            "rds",
            "ecs",
            "eks",
            "aws lambda",
            "glue",
            "athena",
        ),
        "infra",
    ),
    SkillSpec(
        "GCP", ("gcp", "google cloud", "google cloud platform", "cloud run", "dataflow"), "infra"
    ),
    SkillSpec("Azure", ("azure", "microsoft azure", "azure data factory", "synapse"), "infra"),
    SkillSpec("Linux", ("linux", "ubuntu", "bash", "shell script"), "infra"),
    SkillSpec("Git", ("git", "github", "gitlab"), "infra"),
    SkillSpec(
        "CI/CD", ("ci/cd", "ci cd", "github actions", "gitlab ci", "integracao continua"), "infra"
    ),
    SkillSpec(
        "Observabilidade",
        ("observabilidade", "observability", "prometheus", "grafana", "datadog", "opentelemetry"),
        "infra",
    ),
)

# Implicacoes estritamente factuais (subproduto -> tecnologia base comprovada)
SKILL_IMPLIED_PARENTS: dict[str, tuple[str, ...]] = {
    "FastAPI": ("Python", "REST API"),
    "Django": ("Python",),
    "Flask": ("Python",),
    "SQLAlchemy": ("Python", "SQL"),
    "Pydantic": ("Python",),
    "Pandas": ("Python",),
    "Polars": ("Python",),
    "NumPy": ("Python",),
    "Pytest": ("Python", "Testes Automatizados"),
    "PySpark": ("Apache Spark", "Python"),
    "Databricks": ("Apache Spark",),
    "PostgreSQL": ("SQL",),
    "MySQL": ("SQL",),
    "SQL Server": ("SQL",),
    "Oracle": ("SQL",),
    "BigQuery": ("SQL",),
    "Snowflake": ("SQL",),
    "Redshift": ("SQL",),
    "dbt": ("SQL", "ETL/ELT"),
    "NestJS": ("TypeScript", "Node.js"),
    "Next.js": ("React", "TypeScript"),
    "Spring Boot": ("Java",),
}

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "apis": ("api", "apis", "endpoint", "endpoints", "integracao", "integracoes", "webhooks"),
    "cloud": ("cloud", "nuvem", "aws", "gcp", "azure", "serverless"),
    "dados": (
        "dados",
        "data",
        "analytics",
        "bi",
        "metricas",
        "kpis",
        "governanca",
        "qualidade de dados",
    ),
    "streaming": (
        "streaming",
        "tempo real",
        "real-time",
        "realtime",
        "eventos",
        "event-driven",
        "mensageria",
    ),
    "escalabilidade": (
        "escalabilidade",
        "alta disponibilidade",
        "performance",
        "latencia",
        "concorrencia",
        "cache",
    ),
    "fintech": ("fintech", "pagamentos", "pix", "bancario", "credito", "billing", "financeiro"),
    "saas": ("saas", "b2b", "b2c", "ecommerce", "e-commerce", "marketplace"),
    "seguranca": ("seguranca", "oauth", "jwt", "autenticacao", "autorizacao", "lgpd"),
    "agil": ("agile", "scrum", "kanban", "code review", "observabilidade", "automacao"),
}

_PORTUGUESE_STOPWORDS = {
    "para",
    "como",
    "mais",
    "sobre",
    "vaga",
    "empresa",
    "nosso",
    "nossa",
    "time",
    "equipe",
    "trabalho",
    "atuar",
    "desenvolvimento",
    "experiencia",
    "conhecimento",
    "conhecimentos",
    "requisitos",
    "desejavel",
    "diferenciais",
    "beneficios",
    "modelo",
    "candidatura",
    "perfil",
    "area",
    "fazer",
    "parte",
    "atraves",
    "alem",
    "entre",
    "voce",
    "esta",
    "este",
    "essa",
    "esse",
    "com",
    "sem",
    "por",
    "uma",
    "uns",
    "das",
    "dos",
    "que",
    "and",
    "the",
    "with",
    "for",
    "you",
    "our",
    "work",
    "team",
    "will",
    "have",
    "from",
    "this",
    "that",
    "your",
}

_ACTION_VERBS = (
    "desenvolv",
    "arquitet",
    "constru",
    "implement",
    "otimiz",
    "reduz",
    "aument",
    "lider",
    "mant",
    "migra",
    "automatiz",
    "estrutur",
    "integr",
    "escal",
    "built",
    "designed",
    "implemented",
    "reduced",
    "increased",
    "optimized",
    "led",
    "migrated",
)


def _compile_alias_pattern(alias: str) -> re.Pattern[str]:
    lowered = alias.lower()
    escaped = re.escape(lowered)
    left_boundary = r"(?<![a-z0-9+#_.])" if lowered.startswith(".") else r"(?<![a-z0-9+#_])"
    return re.compile(rf"{left_boundary}{escaped}(?![a-z0-9+#_])")


_COMPILED_SKILL_PATTERNS: list[tuple[SkillSpec, tuple[re.Pattern[str], ...]]] = [
    (spec, tuple(_compile_alias_pattern(alias) for alias in spec.aliases)) for spec in SKILL_SPECS
]

_NICE_HEADER_RE = re.compile(
    r"\b(?:diferenciais|diferencial|desejavel|desejaveis|sera um plus"
    r"|nice to have|bonus|preferred)\b"
)
_REQ_HEADER_RE = re.compile(
    r"\b(?:requisitos|obrigatorio|obrigatorios|o que buscamos|o que esperamos"
    r"|qualificacoes|requirements|must have)\b"
)


def extract_canonical_skills(text: str | None) -> list[str]:
    """Extrai habilidades tecnicas canonicas ordenadas pela primeira ocorrencia."""
    normalized = strip_accents_lower(text)
    if not normalized:
        return []

    hits: list[tuple[int, str]] = []
    for spec, patterns in _COMPILED_SKILL_PATTERNS:
        earliest: int | None = None
        for pattern in patterns:
            match = pattern.search(normalized)
            if match is not None and (earliest is None or match.start() < earliest):
                earliest = match.start()
        if earliest is not None:
            hits.append((earliest, spec.canonical))

    hits.sort(key=lambda item: item[0])
    return [canonical for _, canonical in hits]


def infer_work_model(text: str | None) -> WorkModel:
    """Detecta modalidade de trabalho (Remoto/Hibrido/Presencial) a partir do texto."""
    normalized = strip_accents_lower(text)
    if not normalized:
        return WorkModel.UNSPECIFIED

    if re.search(r"\bhibrid[oa]\b|\bhybrid\b", normalized):
        return WorkModel.HYBRID
    if re.search(
        r"\bremoto\b|\bremote\b|\bhome\s*office\b|\b100%\s*remoto\b|\bteletrabalho\b",
        normalized,
    ):
        return WorkModel.REMOTE
    if re.search(r"\bpresencial\b|\bon-?site\b|\bno local\b", normalized):
        return WorkModel.ONSITE
    return WorkModel.UNSPECIFIED


def infer_seniority(title: str | None, description: str | None = None) -> str | None:
    """Detecta senioridade padronizada em PT-BR a partir de titulo e descricao."""
    title_norm = strip_accents_lower(title)
    desc_norm = strip_accents_lower(description)

    for source_text in (title_norm, desc_norm):
        if not source_text:
            continue
        if re.search(r"\b(?:estagio|estagiario|intern|internship|trainee|aprendiz)\b", source_text):
            return "Estagio/Trainee"
        if re.search(
            r"\b(?:principal|staff|especialista|tech lead|arquiteto|head|lead)\b", source_text
        ):
            return "Especialista/Lead"
        if re.search(r"\b(?:senior|sr)\b\.?", source_text):
            return "Senior"
        if re.search(r"\b(?:pleno|pl|mid-level|mid level|pleno/senior)\b\.?", source_text):
            return "Pleno"
        if re.search(r"\b(?:junior|jr|entry[- ]level)\b\.?", source_text):
            return "Junior"

    return None


def extract_job_keywords(title: str, description_raw: str) -> dict[str, Any]:
    """Extrai habilidades obrigatorias/desejaveis, dominio e atributos da vaga."""
    combined = f"{title}\n{description_raw}".strip()
    all_skills = extract_canonical_skills(combined)

    normalized_desc = strip_accents_lower(description_raw)
    required_skills: list[str] = []
    nice_to_have_skills: list[str] = []

    nice_match = _NICE_HEADER_RE.search(normalized_desc)
    req_match = _REQ_HEADER_RE.search(normalized_desc)
    if nice_match and (req_match is None or nice_match.start() >= req_match.start()):
        before_nice = f"{title}\n{normalized_desc[: nice_match.start()]}"
        after_nice = normalized_desc[nice_match.start() :]
        required_set = set(extract_canonical_skills(before_nice))
        nice_set = set(extract_canonical_skills(after_nice)) - required_set
        required_skills = [s for s in all_skills if s in required_set]
        nice_to_have_skills = [s for s in all_skills if s in nice_set]
    else:
        required_skills = list(all_skills)

    domain_hits: list[str] = []
    normalized_combined = strip_accents_lower(combined)
    for domain_label, terms in DOMAIN_KEYWORDS.items():
        if any(
            re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", normalized_combined)
            for term in terms
        ):
            domain_hits.append(domain_label)

    return {
        "hard_skills": all_skills,
        "required_skills": required_skills,
        "nice_to_have_skills": nice_to_have_skills,
        "domain_keywords": domain_hits,
        "detected_seniority": infer_seniority(title, description_raw),
        "detected_work_model": infer_work_model(combined).value,
    }


def _collect_profile_skills(profile: MasterProfile) -> set[str]:
    """Reune todas as skills factuais do MasterProfile sem invencao."""
    chunks: list[str] = [
        profile.target_role or "",
        profile.base_summary or "",
    ]

    for values in (profile.skills or {}).values():
        if isinstance(values, Iterable) and not isinstance(values, (str, bytes)):
            chunks.extend(str(item) for item in values)

    for exp in profile.experiences or []:
        if not isinstance(exp, dict):
            continue
        chunks.append(str(exp.get("role", "")))
        for tech in exp.get("technologies") or []:
            chunks.append(str(tech))
        for bullet in exp.get("bullets") or []:
            chunks.append(str(bullet))

    for proj in profile.projects or []:
        if not isinstance(proj, dict):
            continue
        chunks.append(str(proj.get("description", "")))
        for tech in proj.get("technologies") or []:
            chunks.append(str(tech))

    for cert in profile.certifications or []:
        if isinstance(cert, dict):
            chunks.append(str(cert.get("name", "")))

    direct = set(extract_canonical_skills("\n".join(chunks)))
    expanded = set(direct)
    for skill in direct:
        expanded.update(SKILL_IMPLIED_PARENTS.get(skill, ()))
    return expanded


def _collect_profile_text(profile: MasterProfile) -> str:
    """Concatena textos factuais do perfil para comparacao de titulo/dominio."""
    parts: list[str] = [profile.target_role or "", profile.base_summary or ""]
    for exp in profile.experiences or []:
        if isinstance(exp, dict):
            parts.append(str(exp.get("role", "")))
            parts.extend(str(b) for b in (exp.get("bullets") or []))
            parts.extend(str(t) for t in (exp.get("technologies") or []))
    for proj in profile.projects or []:
        if isinstance(proj, dict):
            parts.append(str(proj.get("name", "")))
            parts.append(str(proj.get("description", "")))
    return "\n".join(parts)


def _detect_track(text: str | None) -> set[str]:
    """Identifica trilhas principais de atuacao (backend, data, fullstack, infra)."""
    norm = strip_accents_lower(text)
    if not norm:
        return set()
    tracks: set[str] = set()
    if re.search(r"\b(?:backend|back-end|back end|api|microsservicos|microservices)\b", norm):
        tracks.add("backend")
    if re.search(
        r"\b(?:dados|data engineer|engenheiro de dados|engenharia de dados|"
        r"analytics|bi|etl|elt|pyspark|airflow|dbt)\b",
        norm,
    ):
        tracks.add("data")
    if re.search(r"\b(?:frontend|front-end|front end|react|angular|vue|ui)\b", norm):
        tracks.add("frontend")
    if re.search(r"\b(?:fullstack|full-stack|full stack)\b", norm):
        tracks.update({"backend", "frontend"})
    if re.search(r"\b(?:devops|sre|infraestrutura|cloud engineer|platform engineer)\b", norm):
        tracks.add("infra")
    return tracks


def _tokenize_meaningful(text: str | None) -> set[str]:
    norm = strip_accents_lower(text)
    tokens = re.findall(r"[a-z]{4,}", norm)
    return {tok for tok in tokens if tok not in _PORTUGUESE_STOPWORDS}


def _compute_hard_skills_score(
    *,
    required_skills: list[str],
    nice_to_have_skills: list[str],
    profile_skills: set[str],
    job_tokens: set[str],
    profile_tokens: set[str],
) -> tuple[float, list[str], list[str]]:
    weighted_total = 0.0
    weighted_matched = 0.0
    matched: list[str] = []
    missing: list[str] = []

    for skill in required_skills:
        weighted_total += 1.0
        if skill in profile_skills:
            weighted_matched += 1.0
            matched.append(skill)
        else:
            missing.append(skill)

    for skill in nice_to_have_skills:
        weighted_total += 0.5
        if skill in profile_skills:
            weighted_matched += 0.5
            if skill not in matched:
                matched.append(skill)
        elif skill not in missing:
            missing.append(skill)

    if weighted_total > 0:
        return round((weighted_matched / weighted_total) * 100.0, 1), matched, missing

    # Fallback deterministico para vagas com descricao muito curta
    if not job_tokens:
        return 50.0, [], []
    overlap = len(job_tokens & profile_tokens)
    ratio = min(1.0, overlap / max(4, min(len(job_tokens), 10)))
    return round(ratio * 100.0, 1), [], []


def _compute_title_seniority_score(
    *,
    job_title: str,
    job_seniority: str | None,
    profile: MasterProfile,
    profile_text: str,
) -> float:
    role_reference = f"{profile.target_role or ''} " + " ".join(
        str(exp.get("role", "")) for exp in (profile.experiences or []) if isinstance(exp, dict)
    )

    job_tracks = _detect_track(job_title)
    profile_tracks = _detect_track(role_reference)
    if job_tracks and profile_tracks:
        track_score = 100.0 if (job_tracks & profile_tracks) else 25.0
    else:
        job_title_tokens = _tokenize_meaningful(job_title)
        profile_role_tokens = _tokenize_meaningful(role_reference)
        if job_title_tokens:
            overlap = len(job_title_tokens & profile_role_tokens)
            track_score = min(100.0, 35.0 + (overlap / len(job_title_tokens)) * 65.0)
        else:
            track_score = 55.0

    profile_seniority = infer_seniority(profile.target_role, profile_text)
    rank = {
        "Estagio/Trainee": 1,
        "Junior": 2,
        "Pleno": 3,
        "Senior": 4,
        "Especialista/Lead": 5,
    }
    if job_seniority and profile_seniority:
        diff = abs(rank[job_seniority] - rank[profile_seniority])
        seniority_score = 100.0 if diff == 0 else (75.0 if diff == 1 else 40.0)
    else:
        seniority_score = 75.0

    return round(0.70 * track_score + 0.30 * seniority_score, 1)


def _compute_domain_score(
    *,
    job_domain_keywords: list[str],
    job_tokens: set[str],
    profile_text: str,
    profile_tokens: set[str],
) -> float:
    profile_norm = strip_accents_lower(profile_text)
    if job_domain_keywords:
        matched_domains = 0
        for label in job_domain_keywords:
            terms = DOMAIN_KEYWORDS.get(label, ())
            if any(
                re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", profile_norm)
                for term in terms
            ):
                matched_domains += 1
        domain_ratio = matched_domains / len(job_domain_keywords)
        return round(domain_ratio * 100.0, 1)

    if not job_tokens:
        return 50.0
    overlap = len(job_tokens & profile_tokens)
    return round(min(100.0, (overlap / max(6, min(len(job_tokens), 18))) * 100.0), 1)


def _compute_structure_score(profile: MasterProfile) -> float:
    score = 0.0
    if profile.base_summary and len(profile.base_summary.strip()) >= 40:
        score += 25.0

    bullets: list[str] = []
    for exp in profile.experiences or []:
        if isinstance(exp, dict):
            bullets.extend(str(b) for b in (exp.get("bullets") or []) if str(b).strip())

    if bullets:
        score += 25.0
        bullets_norm = [strip_accents_lower(b) for b in bullets]
        has_metrics = any(
            re.search(r"\d+%|\d+x|\d+\s*(?:ms|s|k|m|mil|requisicoes|usuarios)", b)
            for b in bullets_norm
        )
        has_action = any(any(verb in b for verb in _ACTION_VERBS) for b in bullets_norm)
        if has_metrics:
            score += 20.0
        if has_action:
            score += 15.0

    total_skill_items = sum(len(v) for v in (profile.skills or {}).values() if isinstance(v, list))
    if total_skill_items >= 4:
        score += 15.0

    return min(100.0, round(score, 1))


def _build_recommendations(
    *,
    matched_skills: list[str],
    missing_skills: list[str],
    profile: MasterProfile,
    structure_score: float,
    title_match_score: float,
    job_title: str,
) -> list[str]:
    recommendations: list[str] = []
    if matched_skills:
        top_matched = ", ".join(matched_skills[:5])
        recommendations.append(
            f"Destaque no resumo do perfil {profile.profile_name} "
            f"sua experiencia comprovada em: {top_matched}."
        )
    if missing_skills:
        top_missing = ", ".join(missing_skills[:5])
        recommendations.append(
            f"Lacunas encontradas na vaga ({top_missing}): "
            "adicione ao Perfil Mestre somente se voce possuir experiencia real."
        )
    if title_match_score < 60.0:
        profile_focus = profile.target_role or profile.profile_name
        recommendations.append(
            f"O foco de '{job_title}' difere parcialmente de '{profile_focus}'; "
            "compare o score com outra trilha."
        )
    if structure_score < 70.0:
        recommendations.append(
            "Inclua verbos de acao e metricas numericas reais nos bullets "
            "do Perfil Mestre para elevar a pontuacao ATS."
        )
    if not recommendations:
        recommendations.append(
            "Excelente aderencia ATS; o perfil selecionado ja cobre "
            "os principais requisitos da vaga."
        )
    return recommendations


def score_job_against_profile(
    *,
    title: str,
    description_raw: str,
    profile: MasterProfile | None,
    preextracted_keywords: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any], dict[str, Any]]:
    """Calcula Score ATS deterministico (0-100) e detalhamento sem nenhuma chamada LLM."""
    keywords = preextracted_keywords or extract_job_keywords(title, description_raw)
    required_skills = list(keywords.get("required_skills") or keywords.get("hard_skills") or [])
    nice_to_have = list(keywords.get("nice_to_have_skills") or [])
    domain_keywords = list(keywords.get("domain_keywords") or [])
    detected_seniority = keywords.get("detected_seniority")

    if profile is None:
        breakdown = {
            "profile_id": None,
            "profile_name": None,
            "matched_skills": [],
            "missing_skills": list(keywords.get("hard_skills") or []),
            "hard_skills_score": 0.0,
            "title_match_score": 0.0,
            "domain_keywords_score": 0.0,
            "structure_score": 0.0,
            "recommendations": [
                "Cadastre um Perfil Mestre na aba 'Perfil Mestre' para calcular sua aderencia ATS."
            ],
        }
        return 0, breakdown, keywords

    profile_skills = _collect_profile_skills(profile)
    profile_text = _collect_profile_text(profile)
    job_tokens = _tokenize_meaningful(f"{title} {description_raw}")
    profile_tokens = _tokenize_meaningful(profile_text)

    hard_score, matched_skills, missing_skills = _compute_hard_skills_score(
        required_skills=required_skills,
        nice_to_have_skills=nice_to_have,
        profile_skills=profile_skills,
        job_tokens=job_tokens,
        profile_tokens=profile_tokens,
    )
    title_score = _compute_title_seniority_score(
        job_title=title,
        job_seniority=detected_seniority,
        profile=profile,
        profile_text=profile_text,
    )
    domain_score = _compute_domain_score(
        job_domain_keywords=domain_keywords,
        job_tokens=job_tokens,
        profile_text=profile_text,
        profile_tokens=profile_tokens,
    )
    structure_score = _compute_structure_score(profile)

    weighted = 0.45 * hard_score + 0.25 * title_score + 0.20 * domain_score + 0.10 * structure_score
    final_score = max(0, min(100, round(weighted)))

    recommendations = _build_recommendations(
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        profile=profile,
        structure_score=structure_score,
        title_match_score=title_score,
        job_title=title,
    )

    breakdown = {
        "profile_id": str(profile.id),
        "profile_name": profile.profile_name,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "hard_skills_score": hard_score,
        "title_match_score": title_score,
        "domain_keywords_score": domain_score,
        "structure_score": structure_score,
        "recommendations": recommendations,
    }
    return final_score, breakdown, keywords
