"""Gerador de curriculos ATS-Clean em coluna unica: HTML/CSS, PDF (fpdf2) e DOCX (python-docx)."""

from __future__ import annotations

import html
import io
import os
import re
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from fpdf import FPDF

from app.core.config import settings
from app.schemas.tailored_resume import TailoredContentSchema
from app.services.collectors.deduplicator import strip_accents_lower

_SKILL_CATEGORY_LABELS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "languages": "Linguagens",
        "frameworks": "Frameworks e Bibliotecas",
        "databases": "Bancos de Dados",
        "devops": "Cloud e DevOps",
        "tools": "Ferramentas e Arquitetura",
        "soft_skills": "Competências Comportamentais",
        "languages_spoken": "Idiomas",
    },
    "en": {
        "languages": "Languages",
        "frameworks": "Frameworks & Libraries",
        "databases": "Databases",
        "devops": "Cloud & DevOps",
        "tools": "Tools & Architecture",
        "soft_skills": "Soft Skills",
        "languages_spoken": "Spoken Languages",
    },
}

_SECTION_LABELS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "summary": "RESUMO PROFISSIONAL",
        "skills": "COMPETÊNCIAS TÉCNICAS",
        "experience": "EXPERIÊNCIA PROFISSIONAL",
        "projects": "PROJETOS RELEVANTES",
        "education": "FORMAÇÃO ACADÊMICA",
        "certifications": "CERTIFICAÇÕES",
        "present": "Atual",
        "stack": "Tecnologias:",
    },
    "en": {
        "summary": "PROFESSIONAL SUMMARY",
        "skills": "TECHNICAL SKILLS",
        "experience": "PROFESSIONAL EXPERIENCE",
        "projects": "RELEVANT PROJECTS",
        "education": "EDUCATION",
        "certifications": "CERTIFICATIONS",
        "present": "Present",
        "stack": "Tech stack:",
    },
}

_FONT_CANDIDATES: tuple[tuple[str, str, str | None], ...] = (
    (
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/ariali.ttf",
    ),
    (
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "C:/Windows/Fonts/calibrii.ttf",
    ),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
    ),
    (
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
    ),
)


@dataclass(slots=True)
class _NormalizedResumeView:
    """Visao normalizada unica consumida por HTML, DOCX e PDF."""

    full_name: str
    headline: str
    contact_parts: list[str]
    summary: str
    skill_rows: list[tuple[str, str]]
    experiences: list[dict[str, object]]
    projects: list[dict[str, object]]
    education: list[dict[str, str]]
    certifications: list[dict[str, str]]
    labels: dict[str, str]


def _build_normalized_view(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> _NormalizedResumeView:
    lang = "en" if target_language == "en" else "pt-BR"
    labels = _SECTION_LABELS[lang]
    cat_labels = _SKILL_CATEGORY_LABELS[lang]

    contact_parts = [
        item.strip()
        for item in (
            content.location,
            content.email,
            content.phone,
            content.linkedin_url or "",
            content.github_url or "",
            content.portfolio_url or "",
        )
        if item and item.strip()
    ]

    skills_dict = content.skills.model_dump()
    skill_rows: list[tuple[str, str]] = []
    for key, label in cat_labels.items():
        items = [str(v).strip() for v in (skills_dict.get(key) or []) if str(v).strip()]
        if items:
            skill_rows.append((label, ", ".join(items)))

    experiences: list[dict[str, object]] = []
    for exp in content.experiences:
        end_label = labels["present"] if exp.is_current or not exp.end_date else exp.end_date
        period = f"{exp.start_date} - {end_label}".strip(" -")
        experiences.append(
            {
                "role": exp.role,
                "company": exp.company,
                "location": exp.location or "",
                "period": period,
                "technologies": ", ".join(exp.technologies),
                "bullets": list(exp.bullets),
            }
        )

    projects: list[dict[str, object]] = []
    for proj in content.projects:
        projects.append(
            {
                "name": proj.name,
                "role": proj.role or "",
                "url": proj.url or "",
                "description": proj.description,
                "technologies": ", ".join(proj.technologies),
                "highlights": list(proj.highlights),
            }
        )

    education: list[dict[str, str]] = []
    for edu in content.education:
        degree_line = (
            " em ".join(p for p in (edu.degree, edu.field) if p)
            if lang == "pt-BR"
            else (" in ".join(p for p in (edu.degree, edu.field) if p))
        )
        period = " - ".join(p for p in (edu.start_date or "", edu.end_date or "") if p)
        education.append(
            {
                "institution": edu.institution,
                "degree": degree_line,
                "period": period,
            }
        )

    certifications: list[dict[str, str]] = []
    for cert in content.certifications:
        meta = " | ".join(p for p in (cert.issuer, cert.issue_date or "") if p)
        certifications.append({"name": cert.name, "meta": meta})

    return _NormalizedResumeView(
        full_name=content.full_name,
        headline=content.headline,
        contact_parts=contact_parts,
        summary=content.summary.strip(),
        skill_rows=skill_rows,
        experiences=experiences,
        projects=projects,
        education=education,
        certifications=certifications,
        labels=labels,
    )


def render_tailored_resume_html(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> str:
    """Renderiza HTML semantico minimalista de coluna unica para previa ATS."""
    view = _build_normalized_view(content, target_language)
    esc = html.escape
    parts: list[str] = [
        '<div class="ats-resume" style="font-family: Arial, Helvetica, sans-serif; '
        'color: #0f172a; line-height: 1.45; max-width: 780px; margin: 0 auto;">',
        '<header style="border-bottom: 1.5px solid #0f172a; padding-bottom: 10px; '
        'margin-bottom: 14px;">',
        f'<h1 style="margin: 0; font-size: 20px; font-weight: 700;">{esc(view.full_name)}</h1>',
    ]
    if view.headline:
        parts.append(
            f'<p style="margin: 3px 0 0; font-size: 13px; font-weight: 600; color: #334155;">'
            f"{esc(view.headline)}</p>"
        )
    if view.contact_parts:
        contact_joined = " | ".join(esc(c) for c in view.contact_parts)
        parts.append(
            f'<p style="margin: 5px 0 0; font-size: 11px; color: #475569;">{contact_joined}</p>'
        )
    parts.append("</header>")

    def _section_heading(title: str) -> str:
        return (
            '<h2 style="margin: 14px 0 6px; font-size: 12px; font-weight: 700; '
            'letter-spacing: 0.05em; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px;">'
            f"{esc(title)}</h2>"
        )

    if view.summary:
        parts.append(f"<section>{_section_heading(view.labels['summary'])}")
        parts.append(
            f'<p style="margin: 0; font-size: 12px; color: #1e293b;">{esc(view.summary)}</p>'
        )
        parts.append("</section>")

    if view.skill_rows:
        parts.append(f"<section>{_section_heading(view.labels['skills'])}")
        for label, value in view.skill_rows:
            parts.append(
                f'<p style="margin: 2px 0; font-size: 12px;">'
                f"<strong>{esc(label)}:</strong> {esc(value)}</p>"
            )
        parts.append("</section>")

    if view.experiences:
        parts.append(f"<section>{_section_heading(view.labels['experience'])}")
        for exp in view.experiences:
            subtitle = " | ".join(
                p for p in (str(exp["company"]), str(exp["location"]), str(exp["period"])) if p
            )
            parts.append('<div style="margin-bottom: 10px;">')
            parts.append(
                f'<p style="margin: 0; font-size: 12.5px; font-weight: 700;">'
                f"{esc(str(exp['role']))}</p>"
            )
            parts.append(
                f'<p style="margin: 1px 0 4px; font-size: 11.5px; color: #475569;">'
                f"{esc(subtitle)}</p>"
            )
            bullets = exp["bullets"]
            if isinstance(bullets, list) and bullets:
                parts.append('<ul style="margin: 0 0 4px; padding-left: 18px; font-size: 12px;">')
                for bullet in bullets:
                    parts.append(f'<li style="margin-bottom: 2px;">{esc(str(bullet))}</li>')
                parts.append("</ul>")
            tech = str(exp["technologies"])
            if tech:
                parts.append(
                    f'<p style="margin: 0; font-size: 11px; color: #475569;">'
                    f"<strong>{esc(view.labels['stack'])}</strong> {esc(tech)}</p>"
                )
            parts.append("</div>")
        parts.append("</section>")

    if view.projects:
        parts.append(f"<section>{_section_heading(view.labels['projects'])}")
        for proj in view.projects:
            header = " | ".join(p for p in (str(proj["name"]), str(proj["role"])) if p)
            parts.append('<div style="margin-bottom: 8px;">')
            parts.append(
                f'<p style="margin: 0; font-size: 12px; font-weight: 700;">{esc(header)}</p>'
            )
            if proj["description"]:
                proj_desc = esc(str(proj["description"]))
                parts.append(
                    f'<p style="margin: 2px 0; font-size: 12px;">{proj_desc}</p>'
                )
            if proj["technologies"]:
                parts.append(
                    f'<p style="margin: 0; font-size: 11px; color: #475569;">'
                    f"<strong>{esc(view.labels['stack'])}</strong> "
                    f"{esc(str(proj['technologies']))}</p>"
                )
            parts.append("</div>")
        parts.append("</section>")

    if view.education:
        parts.append(f"<section>{_section_heading(view.labels['education'])}")
        for edu in view.education:
            line = " | ".join(p for p in (edu["degree"], edu["institution"], edu["period"]) if p)
            parts.append(f'<p style="margin: 2px 0; font-size: 12px;">{esc(line)}</p>')
        parts.append("</section>")

    if view.certifications:
        parts.append(f"<section>{_section_heading(view.labels['certifications'])}")
        for cert in view.certifications:
            line = " - ".join(p for p in (cert["name"], cert["meta"]) if p)
            parts.append(f'<p style="margin: 2px 0; font-size: 12px;">{esc(line)}</p>')
        parts.append("</section>")

    parts.append("</div>")
    return "\n".join(parts)


def _add_bottom_border(paragraph) -> None:
    """Aplica borda inferior limpa ao titulo de secao no DOCX sem tabelas."""
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "CBD5E1")
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def build_tailored_resume_docx_bytes(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> bytes:
    """Gera DOCX ATS-Clean de coluna unica com python-docx."""
    view = _build_normalized_view(content, target_language)
    doc = Document()

    for section in doc.sections:
        section.top_margin = Cm(1.4)
        section.bottom_margin = Cm(1.4)
        section.left_margin = Cm(1.5)
        section.right_margin = Cm(1.5)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

    name_p = doc.add_paragraph()
    name_p.paragraph_format.space_before = Pt(0)
    name_p.paragraph_format.space_after = Pt(2)
    name_run = name_p.add_run(view.full_name)
    name_run.bold = True
    name_run.font.size = Pt(16)
    name_run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    if view.headline:
        hl_p = doc.add_paragraph()
        hl_p.paragraph_format.space_after = Pt(2)
        hl_run = hl_p.add_run(view.headline)
        hl_run.bold = True
        hl_run.font.size = Pt(11)
        hl_run.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    if view.contact_parts:
        contact_p = doc.add_paragraph(" | ".join(view.contact_parts))
        contact_p.paragraph_format.space_after = Pt(6)
        for run in contact_p.runs:
            run.font.size = Pt(9.5)
            run.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    def _add_section_header(title: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(title)
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
        _add_bottom_border(p)

    if view.summary:
        _add_section_header(view.labels["summary"])
        summary_p = doc.add_paragraph(view.summary)
        summary_p.paragraph_format.space_after = Pt(4)

    if view.skill_rows:
        _add_section_header(view.labels["skills"])
        for label, value in view.skill_rows:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            r_label = p.add_run(f"{label}: ")
            r_label.bold = True
            p.add_run(value)

    if view.experiences:
        _add_section_header(view.labels["experience"])
        for exp in view.experiences:
            title_p = doc.add_paragraph()
            title_p.paragraph_format.space_before = Pt(3)
            title_p.paragraph_format.space_after = Pt(1)
            title_p.paragraph_format.keep_with_next = True
            r_role = title_p.add_run(str(exp["role"]))
            r_role.bold = True
            r_role.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

            subtitle = " | ".join(
                p for p in (str(exp["company"]), str(exp["location"]), str(exp["period"])) if p
            )
            sub_p = doc.add_paragraph(subtitle)
            sub_p.paragraph_format.space_after = Pt(2)
            sub_p.paragraph_format.keep_with_next = True
            for r in sub_p.runs:
                r.font.size = Pt(9.5)
                r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

            bullets = exp["bullets"]
            if isinstance(bullets, list):
                for bullet in bullets:
                    bp = doc.add_paragraph(style="List Bullet")
                    bp.paragraph_format.space_after = Pt(1.5)
                    bp.add_run(str(bullet))

            tech = str(exp["technologies"])
            if tech:
                tp = doc.add_paragraph()
                tp.paragraph_format.space_after = Pt(3)
                rl = tp.add_run(f"{view.labels['stack']} ")
                rl.bold = True
                rl.font.size = Pt(9.5)
                rv = tp.add_run(tech)
                rv.font.size = Pt(9.5)
                rv.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    if view.projects:
        _add_section_header(view.labels["projects"])
        for proj in view.projects:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(1)
            header = " | ".join(p for p in (str(proj["name"]), str(proj["role"])) if p)
            r_h = p.add_run(header)
            r_h.bold = True
            if proj["description"]:
                dp = doc.add_paragraph(str(proj["description"]))
                dp.paragraph_format.space_after = Pt(1)
            if proj["technologies"]:
                tp = doc.add_paragraph(f"{view.labels['stack']} {proj['technologies']}")
                tp.paragraph_format.space_after = Pt(2)
                for r in tp.runs:
                    r.font.size = Pt(9.5)
                    r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    if view.education:
        _add_section_header(view.labels["education"])
        for edu in view.education:
            line = " | ".join(p for p in (edu["degree"], edu["institution"], edu["period"]) if p)
            ep = doc.add_paragraph(line)
            ep.paragraph_format.space_after = Pt(2)

    if view.certifications:
        _add_section_header(view.labels["certifications"])
        for cert in view.certifications:
            line = " - ".join(p for p in (cert["name"], cert["meta"]) if p)
            cp = doc.add_paragraph(line)
            cp.paragraph_format.space_after = Pt(2)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _configure_pdf_fonts(pdf: FPDF) -> tuple[str, bool]:
    """Registra fonte TrueType UTF-8 do sistema ou cai para Helvetica Latin-1."""
    for regular, bold, italic in _FONT_CANDIDATES:
        reg_path = Path(regular)
        if not reg_path.exists():
            continue
        pdf.add_font("WorkPassSans", "", str(reg_path))
        bold_path = Path(bold)
        pdf.add_font("WorkPassSans", "B", str(bold_path if bold_path.exists() else reg_path))
        if italic and Path(italic).exists():
            pdf.add_font("WorkPassSans", "I", italic)
        else:
            pdf.add_font("WorkPassSans", "I", str(reg_path))
        return "WorkPassSans", True
    return "Helvetica", False


def _pdf_text(text: str, unicode_ready: bool) -> str:
    if unicode_ready:
        return text
    return text.encode("latin-1", errors="replace").decode("latin-1")


def build_tailored_resume_pdf_bytes(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> bytes:
    """Gera PDF ATS-Clean de coluna unica com texto selecionavel via fpdf2."""
    view = _build_normalized_view(content, target_language)
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_margins(15, 14, 15)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    font_family, unicode_ready = _configure_pdf_fonts(pdf)
    content_width = pdf.w - pdf.l_margin - pdf.r_margin

    def _safe(value: str) -> str:
        return _pdf_text(value, unicode_ready)

    def _section(title: str) -> None:
        pdf.ln(3)
        pdf.set_font(font_family, "B", 10.5)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(content_width, 6, _safe(title), new_x="LMARGIN", new_y="NEXT")
        y = pdf.get_y()
        pdf.set_draw_color(203, 213, 225)
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(2)

    pdf.set_font(font_family, "B", 15)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(content_width, 7, _safe(view.full_name))

    if view.headline:
        pdf.set_font(font_family, "B", 10.5)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(content_width, 5.5, _safe(view.headline))

    if view.contact_parts:
        pdf.set_font(font_family, "", 9)
        pdf.set_text_color(71, 85, 105)
        pdf.multi_cell(content_width, 4.8, _safe(" | ".join(view.contact_parts)))

    if view.summary:
        _section(view.labels["summary"])
        pdf.set_font(font_family, "", 10)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(content_width, 5, _safe(view.summary))

    if view.skill_rows:
        _section(view.labels["skills"])
        for label, value in view.skill_rows:
            pdf.set_font(font_family, "B", 9.5)
            pdf.set_text_color(15, 23, 42)
            pdf.write(5, _safe(f"{label}: "))
            pdf.set_font(font_family, "", 9.5)
            pdf.set_text_color(30, 41, 59)
            pdf.multi_cell(0, 5, _safe(value), new_x="LMARGIN", new_y="NEXT")

    if view.experiences:
        _section(view.labels["experience"])
        for exp in view.experiences:
            pdf.set_font(font_family, "B", 10.5)
            pdf.set_text_color(15, 23, 42)
            pdf.multi_cell(content_width, 5.5, _safe(str(exp["role"])))

            subtitle = " | ".join(
                p for p in (str(exp["company"]), str(exp["location"]), str(exp["period"])) if p
            )
            pdf.set_font(font_family, "I", 9.2)
            pdf.set_text_color(71, 85, 105)
            pdf.multi_cell(content_width, 4.8, _safe(subtitle))

            bullets = exp["bullets"]
            if isinstance(bullets, list):
                pdf.set_font(font_family, "", 9.8)
                pdf.set_text_color(30, 41, 59)
                for bullet in bullets:
                    pdf.set_x(pdf.l_margin + 3)
                    pdf.multi_cell(content_width - 3, 4.8, _safe(f"- {bullet}"))

            tech = str(exp["technologies"])
            if tech:
                pdf.set_font(font_family, "", 9)
                pdf.set_text_color(71, 85, 105)
                pdf.multi_cell(content_width, 4.5, _safe(f"{view.labels['stack']} {tech}"))
            pdf.ln(1.8)

    if view.projects:
        _section(view.labels["projects"])
        for proj in view.projects:
            header = " | ".join(p for p in (str(proj["name"]), str(proj["role"])) if p)
            pdf.set_font(font_family, "B", 10)
            pdf.set_text_color(15, 23, 42)
            pdf.multi_cell(content_width, 5, _safe(header))
            if proj["description"]:
                pdf.set_font(font_family, "", 9.5)
                pdf.set_text_color(30, 41, 59)
                pdf.multi_cell(content_width, 4.8, _safe(str(proj["description"])))
            if proj["technologies"]:
                pdf.set_font(font_family, "", 9)
                pdf.set_text_color(71, 85, 105)
                pdf.multi_cell(
                    content_width,
                    4.5,
                    _safe(f"{view.labels['stack']} {proj['technologies']}"),
                )
            pdf.ln(1.5)

    if view.education:
        _section(view.labels["education"])
        pdf.set_font(font_family, "", 9.8)
        pdf.set_text_color(30, 41, 59)
        for edu in view.education:
            line = " | ".join(p for p in (edu["degree"], edu["institution"], edu["period"]) if p)
            pdf.multi_cell(content_width, 4.8, _safe(line))

    if view.certifications:
        _section(view.labels["certifications"])
        pdf.set_font(font_family, "", 9.8)
        pdf.set_text_color(30, 41, 59)
        for cert in view.certifications:
            line = " - ".join(p for p in (cert["name"], cert["meta"]) if p)
            pdf.multi_cell(content_width, 4.8, _safe(line))

    return bytes(pdf.output())


def _safe_filename_slug(raw: str) -> str:
    norm = strip_accents_lower(raw)
    slug = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return slug[:40] or "vaga"


def _write_bytes_atomic(target_path: Path, data: bytes) -> None:
    """Grava arquivo binario atomicamente via arquivo temporario no mesmo diretorio."""
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=target_path.parent,
            prefix=f".{target_path.stem}-",
            suffix=f"{target_path.suffix}.tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def export_tailored_resume_files(
    *,
    resume_id: uuid.UUID,
    company_name: str,
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> tuple[str, str, str]:
    """Grava PDF e DOCX ATS-Clean no diretorio configurado e retorna caminhos + HTML."""
    base_dir = settings.resumes_output_path.resolve()
    target_dir = (base_dir / str(resume_id)).resolve()
    if not target_dir.is_relative_to(base_dir):
        raise ValueError("Caminho de exportacao invalido fora de RESUMES_OUTPUT_DIR.")
    target_dir.mkdir(parents=True, exist_ok=True)

    slug = _safe_filename_slug(company_name)
    short_id = str(resume_id).split("-")[0]
    pdf_file = (target_dir / f"curriculo-{slug}-{short_id}.pdf").resolve()
    docx_file = (target_dir / f"curriculo-{slug}-{short_id}.docx").resolve()
    if not pdf_file.is_relative_to(base_dir) or not docx_file.is_relative_to(base_dir):
        raise ValueError("Caminho de arquivo invalido fora de RESUMES_OUTPUT_DIR.")

    pdf_bytes = build_tailored_resume_pdf_bytes(content, target_language=target_language)
    docx_bytes = build_tailored_resume_docx_bytes(content, target_language=target_language)

    _write_bytes_atomic(pdf_file, pdf_bytes)
    _write_bytes_atomic(docx_file, docx_bytes)

    html_preview = render_tailored_resume_html(content, target_language=target_language)
    return str(pdf_file), str(docx_file), html_preview
