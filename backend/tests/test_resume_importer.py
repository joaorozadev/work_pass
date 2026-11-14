"""Testes do importador deterministico de curriculos em PDF e DOCX."""

import io

import docx
from fpdf import FPDF
from httpx import AsyncClient


def _make_sample_docx_bytes() -> bytes:
    document = docx.Document()
    document.add_paragraph("Mariana Costa")
    document.add_paragraph(
        "Sao Paulo, SP | mariana.costa@example.com | (11) 98888-7777 | "
        "linkedin.com/in/marianacosta | github.com/marianacosta"
    )
    document.add_paragraph("Resumo Profissional")
    document.add_paragraph(
        "Engenheira de Dados com foco em pipelines escalaveis com Python, SQL e Airflow."
    )
    document.add_paragraph("Experiencia Profissional")
    document.add_paragraph("Engenheira de Dados Senior | Banco Digital | 03/2023 - Atual")
    document.add_paragraph("- Construiu pipelines ETL com PySpark, dbt e BigQuery.")
    document.add_paragraph("- Orquestrou fluxos diarios usando Airflow e Docker.")
    document.add_paragraph("Formacao Academica")
    document.add_paragraph("Bacharelado em Engenharia de Computacao - UNICAMP | 2016 - 2020")
    document.add_paragraph("Habilidades")
    document.add_paragraph("Python, SQL, PySpark, dbt, Airflow, BigQuery, Docker, Git")
    document.add_paragraph("Projetos")
    document.add_paragraph(
        "DataLake BR: Plataforma analitica open-source com DuckDB e Python https://datalake.example.com"
    )
    document.add_paragraph("Certificacoes")
    document.add_paragraph("Google Professional Data Engineer - Google Cloud (2024)")
    document.add_paragraph("Idiomas")
    document.add_paragraph("Portugues (Nativo)")
    document.add_paragraph("Ingles (Fluente)")

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _make_sample_pdf_bytes() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    lines = [
        "Carlos Eduardo Lima",
        "Belo Horizonte, MG | carlos.lima@example.com | +55 31 99777-6666",
        "https://linkedin.com/in/carloslima | https://github.com/carloslima",
        "Resumo",
        "Desenvolvedor Backend Python especializado em FastAPI e PostgreSQL.",
        "Experiencia",
        "Desenvolvedor Backend | Fintech Minas | Jan 2022 - Atual",
        "- Implementou microsservicos com Python, FastAPI, SQLAlchemy e PostgreSQL.",
        "- Configurou pipelines CI/CD com Docker e GitHub Actions.",
        "Formacao",
        "Sistemas de Informacao - UFMG | 2017 - 2021",
        "Habilidades",
        "Python, FastAPI, PostgreSQL, Docker, Redis, Pytest",
    ]
    for line in lines:
        pdf.cell(0, 7, text=line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


async def test_import_docx_extracts_structured_draft(api_client: AsyncClient) -> None:
    """Importacao de DOCX deve extrair contatos, experiencias, formacao e skills."""
    docx_bytes = _make_sample_docx_bytes()
    response = await api_client.post(
        "/api/v1/master-profiles/import",
        data={"profile_name": "Dados"},
        files={
            "file": (
                "curriculo_dados.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    payload = response.json()
    draft = payload["profile_draft"]

    assert draft["profile_name"] == "Dados"
    assert draft["full_name"] == "Mariana Costa"
    assert draft["email"] == "mariana.costa@example.com"
    assert draft["linkedin_url"] == "https://linkedin.com/in/marianacosta"
    assert draft["github_url"] == "https://github.com/marianacosta"
    assert "Python" in draft["skills"]["languages"]
    assert "PySpark" in draft["skills"]["frameworks"]
    assert "BigQuery" in draft["skills"]["databases"]
    assert "Portugues (Nativo)" in draft["skills"]["languages_spoken"]
    assert len(draft["experiences"]) == 1
    assert draft["experiences"][0]["role"] == "Engenheira de Dados Senior"
    assert draft["experiences"][0]["company"] == "Banco Digital"
    assert draft["experiences"][0]["is_current"] is True
    assert len(draft["experiences"][0]["bullets"]) == 2
    assert len(draft["education"]) == 1
    assert len(draft["projects"]) == 1
    assert len(draft["certifications"]) == 1


async def test_import_pdf_extracts_structured_draft(api_client: AsyncClient) -> None:
    """Importacao de PDF deve extrair texto e estruturar rascunho deterministico."""
    pdf_bytes = _make_sample_pdf_bytes()
    response = await api_client.post(
        "/api/v1/master-profiles/import",
        data={"profile_name": "Backend"},
        files={"file": ("curriculo_backend.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 200
    payload = response.json()
    draft = payload["profile_draft"]

    assert draft["profile_name"] == "Backend"
    assert draft["full_name"] == "Carlos Eduardo Lima"
    assert draft["email"] == "carlos.lima@example.com"
    assert "FastAPI" in draft["skills"]["frameworks"]
    assert "PostgreSQL" in draft["skills"]["databases"]
    assert len(draft["experiences"]) == 1
    assert draft["experiences"][0]["company"] == "Fintech Minas"
    assert draft["experiences"][0]["is_current"] is True


async def test_import_rejects_invalid_and_corrupted_files(api_client: AsyncClient) -> None:
    """Rejeita extensoes invalidas, arquivo vazio e PDF/DOCX corrompidos."""
    bad_ext = await api_client.post(
        "/api/v1/master-profiles/import",
        files={"file": ("curriculo.txt", b"conteudo qualquer", "text/plain")},
    )
    assert bad_ext.status_code == 400

    empty_file = await api_client.post(
        "/api/v1/master-profiles/import",
        files={"file": ("vazio.pdf", b"", "application/pdf")},
    )
    assert empty_file.status_code == 400

    corrupt_pdf = await api_client.post(
        "/api/v1/master-profiles/import",
        files={"file": ("quebrado.pdf", b"%PDF-corrompido-xyz", "application/pdf")},
    )
    assert corrupt_pdf.status_code == 422

    corrupt_docx = await api_client.post(
        "/api/v1/master-profiles/import",
        files={
            "file": (
                "quebrado.docx",
                b"nao-e-um-zip-docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert corrupt_docx.status_code == 422

    oversized = b"%PDF-" + (b"0" * (5 * 1024 * 1024 + 128))
    too_large_res = await api_client.post(
        "/api/v1/master-profiles/import",
        files={"file": ("grande.pdf", oversized, "application/pdf")},
    )
    assert too_large_res.status_code == 413
