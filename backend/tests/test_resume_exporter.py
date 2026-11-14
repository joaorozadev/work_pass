"""Testes para exportacao ATS-Clean em HTML, PDF (pdfplumber) e DOCX (python-docx)."""

from __future__ import annotations

import uuid
from pathlib import Path

import pdfplumber
import pytest
from docx import Document

from app.core.config import settings
from app.schemas.master_profile import (
    CertificationItem,
    EducationItem,
    ExperienceItem,
    ProjectItem,
    SkillsGroup,
)
from app.schemas.tailored_resume import TailoredContentSchema
from app.services.resume_exporter import export_tailored_resume_files


def _sample_tailored_content() -> TailoredContentSchema:
    return TailoredContentSchema(
        full_name="João da Conceição",
        email="joao@example.com",
        phone="+55 11 99999-1111",
        location="São Paulo, SP",
        linkedin_url="https://linkedin.com/in/joaodev",
        github_url="https://github.com/joaodev",
        headline="Desenvolvedor Backend Python Sênior",
        summary=(
            "Engenheiro Backend com 6 anos de experiência em APIs REST de alta "
            "disponibilidade, automação e bancos PostgreSQL em nuvem AWS."
        ),
        experiences=[
            ExperienceItem(
                company="Nubank",
                role="Desenvolvedor Backend Sênior",
                start_date="2023-01",
                end_date=None,
                is_current=True,
                location="Remoto",
                technologies=["Python", "FastAPI", "PostgreSQL", "Docker"],
                bullets=[
                    "Arquitetou microsserviços assíncronos reduzindo latência em 35%.",
                    "Implementou suíte automatizada com Pytest e integração contínua.",
                ],
            )
        ],
        education=[
            EducationItem(
                institution="USP",
                degree="Bacharelado",
                field="Ciência da Computação",
                start_date="2017",
                end_date="2021",
            )
        ],
        skills=SkillsGroup(
            languages=["Python", "SQL"],
            frameworks=["FastAPI", "SQLAlchemy"],
            databases=["PostgreSQL", "Redis"],
            devops=["Docker", "AWS"],
        ),
        projects=[
            ProjectItem(
                name="WorkPass",
                role="Criador",
                technologies=["Python", "FastAPI", "PostgreSQL"],
                description="Plataforma local-first de rastreamento ATS.",
            )
        ],
        certifications=[
            CertificationItem(
                name="AWS Certified Developer",
                issuer="Amazon Web Services",
                issue_date="2025",
            )
        ],
    )


def test_export_generates_ats_clean_pdf_docx_and_html(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "resumes_output_dir", str(tmp_path))
    resume_id = uuid.uuid4()
    content = _sample_tailored_content()

    pdf_path, docx_path, html_preview = export_tailored_resume_files(
        resume_id=resume_id,
        company_name="Nubank S.A.",
        content=content,
        target_language="pt-BR",
    )

    assert Path(pdf_path).exists()
    assert Path(docx_path).exists()
    assert Path(pdf_path).resolve().is_relative_to(tmp_path.resolve())
    assert "João da Conceição" in html_preview
    assert "RESUMO PROFISSIONAL" in html_preview

    # Verifica leitura do PDF pelo pdfplumber mantendo acentuacao PT-BR e coluna unica
    with pdfplumber.open(pdf_path) as pdf:
        pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "João da Conceição" in pdf_text
    assert "Desenvolvedor Backend Sênior" in pdf_text
    assert "Arquitetou microsserviços assíncronos" in pdf_text
    assert "São Paulo, SP" in pdf_text

    # Verifica DOCX sem tabelas (ATS-clean) e conteudo completo
    doc = Document(docx_path)
    assert len(doc.tables) == 0
    docx_text = "\n".join(p.text for p in doc.paragraphs)
    assert "João da Conceição" in docx_text
    assert "Nubank" in docx_text
    assert "RESUMO PROFISSIONAL" in docx_text
    assert "AWS Certified Developer" in docx_text
