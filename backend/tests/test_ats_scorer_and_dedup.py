"""Testes unitarios deterministicos para deduplicacao de vagas e Score ATS."""

import uuid

from app.models.enums import WorkModel
from app.models.master_profile import MasterProfile
from app.services.ats_scorer import (
    extract_canonical_skills,
    extract_job_keywords,
    infer_seniority,
    infer_work_model,
    score_job_against_profile,
)
from app.services.collectors.deduplicator import canonicalize_url, compute_dedup_hash


def _make_backend_profile() -> MasterProfile:
    return MasterProfile(
        id=uuid.uuid4(),
        profile_name="Backend Python",
        target_role="Desenvolvedor Backend Python Senior",
        is_default=True,
        full_name="Joao Silva",
        email="joao@example.com",
        phone="11999999999",
        location="Sao Paulo, SP",
        base_summary=(
            "Engenheiro Backend com 6 anos de experiencia em APIs REST de alta disponibilidade, "
            "microsservicos em cloud AWS, pagamentos e observabilidade."
        ),
        experiences=[
            {
                "company": "Fintech BR",
                "role": "Desenvolvedor Backend Senior",
                "start_date": "2022-01",
                "end_date": None,
                "is_current": True,
                "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis", "AWS"],
                "bullets": [
                    "Arquitetou APIs REST assincronas em FastAPI reduzindo latencia em 35%.",
                    "Implementou pipelines CI/CD e testes automatizados com Pytest.",
                ],
            }
        ],
        skills={
            "languages": ["Python", "SQL"],
            "frameworks": ["FastAPI", "SQLAlchemy", "Pydantic", "Pytest"],
            "databases": ["PostgreSQL", "Redis"],
            "devops": ["Docker", "AWS", "GitHub Actions"],
        },
        projects=[],
        certifications=[],
    )


def _make_data_profile() -> MasterProfile:
    return MasterProfile(
        id=uuid.uuid4(),
        profile_name="Engenharia de Dados",
        target_role="Engenheiro de Dados Pleno",
        is_default=False,
        full_name="Joao Silva",
        email="joao@example.com",
        phone="11999999999",
        location="Sao Paulo, SP",
        base_summary=(
            "Engenheiro de Dados focado em pipelines ETL/ELT escalaveis, "
            "Data Warehouse, governanca de dados e analytics em nuvem."
        ),
        experiences=[
            {
                "company": "DataCorp",
                "role": "Engenheiro de Dados Pleno",
                "start_date": "2023-01",
                "end_date": None,
                "is_current": True,
                "technologies": ["Python", "PySpark", "Apache Airflow", "dbt", "BigQuery"],
                "bullets": [
                    "Construiu pipelines ETL diarios processando 200GB com PySpark e dbt.",
                    "Otimizou consultas no BigQuery reduzindo custo em 40%.",
                ],
            }
        ],
        skills={
            "languages": ["Python", "SQL"],
            "frameworks": ["PySpark", "Pandas", "dbt", "Apache Airflow"],
            "databases": ["BigQuery", "PostgreSQL"],
            "devops": ["Docker", "GCP"],
        },
        projects=[],
        certifications=[],
    )


def test_dedup_hash_normalizes_cross_portal_variants() -> None:
    hash_linkedin = compute_dedup_hash(
        company_name="Nubank S.A.",
        title="Desenvolvedor(a) Backend Python (Remoto)",
        url="https://www.linkedin.com/jobs/view/123?utm_source=feed",
    )
    hash_gupy = compute_dedup_hash(
        company_name="nubank ltda",
        title="Desenvolvedor Backend Python [Remote]",
        url="https://nubank.gupy.io/jobs/999",
    )
    assert hash_linkedin == hash_gupy

    different_seniority = compute_dedup_hash(
        company_name="Nubank",
        title="Desenvolvedor Backend Python Junior",
        url="https://nubank.gupy.io/jobs/1000",
    )
    assert different_seniority != hash_gupy


def test_dedup_hash_separates_confidential_companies_by_canonical_url() -> None:
    h1 = compute_dedup_hash(
        company_name="Empresa Confidencial",
        title="Engenheiro de Dados",
        url="https://www.vagas.com.br/vagas/v111?utm_medium=email&ref=abc",
    )
    h1_tracking = compute_dedup_hash(
        company_name="Confidencial",
        title="Engenheiro de Dados",
        url="https://www.vagas.com.br/vagas/v111/",
    )
    h2 = compute_dedup_hash(
        company_name="Empresa Confidencial",
        title="Engenheiro de Dados",
        url="https://www.vagas.com.br/vagas/v222",
    )
    assert canonicalize_url("https://www.vagas.com.br/vagas/v111/?utm_source=x") == (
        "https://www.vagas.com.br/vagas/v111"
    )
    assert h1 == h1_tracking
    assert h1 != h2


def test_keyword_extraction_respects_boundaries_and_sections() -> None:
    text = """
    Vaga presencial em Goiania, GO - 100% Hibrido.
    Requisitos obrigatorios: Python, FastAPI, PostgreSQL, Docker. Experiência com C# e .NET ou SQL.
    Diferenciais: Kubernetes, Apache Kafka.
    """
    skills = extract_canonical_skills(text)
    assert "Python" in skills
    assert "FastAPI" in skills
    assert "PostgreSQL" in skills
    assert "Docker" in skills
    assert "C#" in skills
    assert ".NET" in skills
    assert "SQL" in skills
    assert "Go" not in skills  # "Goiania, GO" nao deve gerar falso positivo

    keywords = extract_job_keywords("Desenvolvedor(a) Sr. Python", text)
    assert keywords["detected_seniority"] == "Senior"
    assert keywords["detected_work_model"] == WorkModel.HYBRID.value
    assert "FastAPI" in keywords["required_skills"]
    assert "Kubernetes" in keywords["nice_to_have_skills"]
    assert infer_work_model("Atuacao 100% remoto no Brasil") == WorkModel.REMOTE
    assert infer_seniority("Pessoa Desenvolvedora Jr. Dados") == "Junior"


def test_ats_scorer_differentiates_backend_and_data_profiles() -> None:
    backend_profile = _make_backend_profile()
    data_profile = _make_data_profile()

    backend_job_desc = """
    Buscamos pessoa desenvolvedora backend senior para APIs REST de pagamentos e Pix.
    Requisitos obrigatorios: Python, FastAPI, PostgreSQL, Docker, AWS, Redis e Pytest.
    Diferenciais: Kafka, Terraform.
    """
    score_be_for_be, br_be, _ = score_job_against_profile(
        title="Desenvolvedor Backend Python Senior",
        description_raw=backend_job_desc,
        profile=backend_profile,
    )
    score_data_for_be, _, _ = score_job_against_profile(
        title="Desenvolvedor Backend Python Senior",
        description_raw=backend_job_desc,
        profile=data_profile,
    )

    assert score_be_for_be > score_data_for_be
    assert score_be_for_be >= 75
    assert "FastAPI" in br_be["matched_skills"]
    assert "Kafka" in br_be["missing_skills"]
    assert "Kafka" not in br_be["matched_skills"]
    assert br_be["profile_name"] == "Backend Python"

    data_job_desc = """
    Engenharia de Dados em plataforma analytics com foco em ETL/ELT e Data Warehouse.
    Requisitos: Python, SQL, PySpark, Apache Airflow, dbt e BigQuery.
    """
    score_data_for_data, br_data, _ = score_job_against_profile(
        title="Engenheiro de Dados Pleno",
        description_raw=data_job_desc,
        profile=data_profile,
    )
    score_be_for_data, _, _ = score_job_against_profile(
        title="Engenheiro de Dados Pleno",
        description_raw=data_job_desc,
        profile=backend_profile,
    )

    assert score_data_for_data > score_be_for_data
    assert score_data_for_data >= 75
    assert "PySpark" in br_data["matched_skills"]
    assert "dbt" in br_data["matched_skills"]


def test_ats_scorer_without_profile_returns_zero_cleanly() -> None:
    score, breakdown, keywords = score_job_against_profile(
        title="Dev Python",
        description_raw="Python, FastAPI e Docker em modelo remoto.",
        profile=None,
    )
    assert score == 0
    assert breakdown["matched_skills"] == []
    assert "Python" in breakdown["missing_skills"]
    assert keywords["detected_work_model"] == WorkModel.REMOTE.value
