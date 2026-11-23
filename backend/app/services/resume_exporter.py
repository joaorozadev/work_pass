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
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from fpdf import FPDF

from app.core.config import settings
from app.schemas.tailored_resume import ResumeTemplateStyle, TailoredContentSchema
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
        "highlighted": "Competências em Destaque",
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
        "highlighted": "Core Highlights",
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


@dataclass(frozen=True, slots=True)
class _TemplateStyleConfig:
    """Parametros visuais dos 3 estilos ATS-Clean estritamente em coluna unica."""

    name: ResumeTemplateStyle
    header_centered: bool
    header_accent_bar: bool
    inline_exp_header: bool

    html_font_family: str
    html_line_height: str
    html_header_style: str
    html_name_style: str
    html_headline_style: str
    html_contact_style: str
    html_section_heading_style: str
    html_body_font_size: str
    html_meta_font_size: str
    html_meta_color: str
    html_item_margin_bottom: str
    html_bullet_margin_bottom: str

    accent_rgb: tuple[int, int, int]
    section_rule_rgb: tuple[int, int, int]
    accent_hex: str
    section_rule_hex: str
    section_rule_sz: str

    pdf_margin_lr: float
    pdf_margin_tb: float
    pdf_name_size: float
    pdf_headline_size: float
    pdf_contact_size: float
    pdf_section_size: float
    pdf_body_size: float
    pdf_meta_size: float
    pdf_line_height: float
    pdf_section_ln: float
    pdf_item_ln: float

    docx_margin_tb_cm: float
    docx_margin_lr_cm: float
    docx_name_pt: float
    docx_headline_pt: float
    docx_contact_pt: float
    docx_section_pt: float
    docx_body_pt: float
    docx_meta_pt: float
    docx_section_before_pt: float
    docx_section_after_pt: float
    docx_item_before_pt: float
    docx_bullet_after_pt: float


_STYLE_CONFIGS: dict[ResumeTemplateStyle, _TemplateStyleConfig] = {
    "classic": _TemplateStyleConfig(
        name="classic",
        header_centered=True,
        header_accent_bar=False,
        inline_exp_header=False,
        html_font_family="Arial, Helvetica, sans-serif",
        html_line_height="1.45",
        html_header_style=(
            "text-align: center; border-bottom: 1.5px solid #0f172a; "
            "padding-bottom: 10px; margin-bottom: 14px;"
        ),
        html_name_style="margin: 0; font-size: 20px; font-weight: 700; color: #0f172a;",
        html_headline_style="margin: 3px 0 0; font-size: 13px; font-weight: 600; color: #334155;",
        html_contact_style="margin: 5px 0 0; font-size: 11px; color: #475569;",
        html_section_heading_style=(
            "margin: 14px 0 6px; font-size: 12px; font-weight: 700; color: #0f172a; "
            "letter-spacing: 0.05em; border-bottom: 1px solid #cbd5e1; padding-bottom: 2px;"
        ),
        html_body_font_size="12px",
        html_meta_font_size="11px",
        html_meta_color="#475569",
        html_item_margin_bottom="10px",
        html_bullet_margin_bottom="2px",
        accent_rgb=(15, 23, 42),
        section_rule_rgb=(203, 213, 225),
        accent_hex="0F172A",
        section_rule_hex="CBD5E1",
        section_rule_sz="6",
        pdf_margin_lr=15.0,
        pdf_margin_tb=14.0,
        pdf_name_size=15.0,
        pdf_headline_size=10.5,
        pdf_contact_size=9.0,
        pdf_section_size=10.5,
        pdf_body_size=9.8,
        pdf_meta_size=9.0,
        pdf_line_height=4.8,
        pdf_section_ln=3.0,
        pdf_item_ln=1.8,
        docx_margin_tb_cm=1.4,
        docx_margin_lr_cm=1.5,
        docx_name_pt=16.0,
        docx_headline_pt=11.0,
        docx_contact_pt=9.5,
        docx_section_pt=10.5,
        docx_body_pt=10.5,
        docx_meta_pt=9.5,
        docx_section_before_pt=8.0,
        docx_section_after_pt=4.0,
        docx_item_before_pt=3.0,
        docx_bullet_after_pt=1.5,
    ),
    "compact": _TemplateStyleConfig(
        name="compact",
        header_centered=False,
        header_accent_bar=False,
        inline_exp_header=True,
        html_font_family="Arial, Helvetica, sans-serif",
        html_line_height="1.28",
        html_header_style=(
            "border-bottom: 1px solid #334155; padding-bottom: 6px; margin-bottom: 8px;"
        ),
        html_name_style="margin: 0; font-size: 17.5px; font-weight: 700; color: #0f172a;",
        html_headline_style="margin: 2px 0 0; font-size: 12px; font-weight: 600; color: #334155;",
        html_contact_style="margin: 3px 0 0; font-size: 10.5px; color: #475569;",
        html_section_heading_style=(
            "margin: 9px 0 4px; font-size: 11px; font-weight: 700; color: #0f172a; "
            "letter-spacing: 0.04em; border-bottom: 1px solid #cbd5e1; padding-bottom: 1px;"
        ),
        html_body_font_size="11px",
        html_meta_font_size="10px",
        html_meta_color="#475569",
        html_item_margin_bottom="6px",
        html_bullet_margin_bottom="1px",
        accent_rgb=(15, 23, 42),
        section_rule_rgb=(203, 213, 225),
        accent_hex="334155",
        section_rule_hex="CBD5E1",
        section_rule_sz="4",
        pdf_margin_lr=10.0,
        pdf_margin_tb=9.5,
        pdf_name_size=13.0,
        pdf_headline_size=9.5,
        pdf_contact_size=8.2,
        pdf_section_size=9.5,
        pdf_body_size=8.8,
        pdf_meta_size=8.2,
        pdf_line_height=4.0,
        pdf_section_ln=1.8,
        pdf_item_ln=1.0,
        docx_margin_tb_cm=1.0,
        docx_margin_lr_cm=1.1,
        docx_name_pt=14.0,
        docx_headline_pt=10.0,
        docx_contact_pt=8.5,
        docx_section_pt=9.5,
        docx_body_pt=9.5,
        docx_meta_pt=8.5,
        docx_section_before_pt=5.0,
        docx_section_after_pt=2.0,
        docx_item_before_pt=2.0,
        docx_bullet_after_pt=0.5,
    ),
    "modern": _TemplateStyleConfig(
        name="modern",
        header_centered=False,
        header_accent_bar=True,
        inline_exp_header=False,
        html_font_family="'Segoe UI', Arial, Helvetica, sans-serif",
        html_line_height="1.48",
        html_header_style=(
            "border-left: 4px solid #1e3a5f; padding-left: 12px; "
            "border-bottom: 1px solid #dbe4ef; padding-bottom: 10px; margin-bottom: 16px;"
        ),
        html_name_style="margin: 0; font-size: 21px; font-weight: 700; color: #1e3a5f;",
        html_headline_style="margin: 3px 0 0; font-size: 13.5px; font-weight: 600; color: #334155;",
        html_contact_style="margin: 5px 0 0; font-size: 11px; color: #475569;",
        html_section_heading_style=(
            "margin: 16px 0 7px; font-size: 12px; font-weight: 700; color: #1e3a5f; "
            "letter-spacing: 0.08em; border-bottom: 1.5px solid #1e3a5f; padding-bottom: 3px;"
        ),
        html_body_font_size="12px",
        html_meta_font_size="11px",
        html_meta_color="#1e3a5f",
        html_item_margin_bottom="11px",
        html_bullet_margin_bottom="2.5px",
        accent_rgb=(30, 58, 95),
        section_rule_rgb=(30, 58, 95),
        accent_hex="1E3A5F",
        section_rule_hex="1E3A5F",
        section_rule_sz="8",
        pdf_margin_lr=15.0,
        pdf_margin_tb=14.0,
        pdf_name_size=15.5,
        pdf_headline_size=10.8,
        pdf_contact_size=9.0,
        pdf_section_size=10.5,
        pdf_body_size=9.8,
        pdf_meta_size=9.0,
        pdf_line_height=4.9,
        pdf_section_ln=3.2,
        pdf_item_ln=2.0,
        docx_margin_tb_cm=1.5,
        docx_margin_lr_cm=1.6,
        docx_name_pt=16.5,
        docx_headline_pt=11.0,
        docx_contact_pt=9.5,
        docx_section_pt=10.5,
        docx_body_pt=10.5,
        docx_meta_pt=9.5,
        docx_section_before_pt=9.0,
        docx_section_after_pt=4.0,
        docx_item_before_pt=3.5,
        docx_bullet_after_pt=1.5,
    ),
}


def _resolve_style_config(template_style: str | None) -> _TemplateStyleConfig:
    if template_style in _STYLE_CONFIGS:
        return _STYLE_CONFIGS[template_style]  # type: ignore[index]
    return _STYLE_CONFIGS["classic"]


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
    style: _TemplateStyleConfig


def _build_normalized_view(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> _NormalizedResumeView:
    lang = "en" if target_language == "en" else "pt-BR"
    labels = _SECTION_LABELS[lang]
    cat_labels = _SKILL_CATEGORY_LABELS[lang]
    style = _resolve_style_config(getattr(content, "template_style", "classic"))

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
    seen_skill_norms: set[str] = set()
    for key, label in cat_labels.items():
        items = [str(v).strip() for v in (skills_dict.get(key) or []) if str(v).strip()]
        if items:
            skill_rows.append((label, ", ".join(items)))
            seen_skill_norms.update(strip_accents_lower(item) for item in items)

    extra_highlighted: list[str] = []
    for raw_hl in content.highlighted_skills:
        cleaned = str(raw_hl).strip()
        norm = strip_accents_lower(cleaned)
        if cleaned and norm not in seen_skill_norms:
            seen_skill_norms.add(norm)
            extra_highlighted.append(cleaned)
    if extra_highlighted:
        skill_rows.append((labels["highlighted"], ", ".join(extra_highlighted)))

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
        style=style,
    )


def render_tailored_resume_html(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> str:
    """Renderiza HTML semantico minimalista de coluna unica para previa ATS."""
    view = _build_normalized_view(content, target_language)
    style = view.style
    esc = html.escape
    parts: list[str] = [
        f'<div class="ats-resume ats-resume--{style.name}" '
        f'data-template-style="{style.name}" '
        f'style="font-family: {style.html_font_family}; color: #0f172a; '
        f'line-height: {style.html_line_height}; max-width: 780px; margin: 0 auto;">',
        f'<header style="{style.html_header_style}">',
        f'<h1 style="{style.html_name_style}">{esc(view.full_name)}</h1>',
    ]
    if view.headline:
        parts.append(f'<p style="{style.html_headline_style}">{esc(view.headline)}</p>')
    if view.contact_parts:
        contact_joined = " | ".join(esc(c) for c in view.contact_parts)
        parts.append(f'<p style="{style.html_contact_style}">{contact_joined}</p>')
    parts.append("</header>")

    def _section_heading(title: str) -> str:
        return f'<h2 style="{style.html_section_heading_style}">{esc(title)}</h2>'

    if view.summary:
        parts.append(f"<section>{_section_heading(view.labels['summary'])}")
        parts.append(
            f'<p style="margin: 0; font-size: {style.html_body_font_size}; color: #1e293b;">'
            f"{esc(view.summary)}</p>"
        )
        parts.append("</section>")

    if view.skill_rows:
        parts.append(f"<section>{_section_heading(view.labels['skills'])}")
        for label, value in view.skill_rows:
            parts.append(
                f'<p style="margin: 2px 0; font-size: {style.html_body_font_size};">'
                f"<strong>{esc(label)}:</strong> {esc(value)}</p>"
            )
        parts.append("</section>")

    if view.experiences:
        parts.append(f"<section>{_section_heading(view.labels['experience'])}")
        for exp in view.experiences:
            subtitle = " | ".join(
                p for p in (str(exp["company"]), str(exp["location"]), str(exp["period"])) if p
            )
            parts.append(f'<div style="margin-bottom: {style.html_item_margin_bottom};">')
            if style.inline_exp_header and subtitle:
                parts.append(
                    f'<p style="margin: 0 0 2px; font-size: {style.html_body_font_size};">'
                    f"<strong>{esc(str(exp['role']))}</strong>"
                    f' <span style="color: {style.html_meta_color};">— {esc(subtitle)}</span></p>'
                )
            else:
                parts.append(
                    f'<p style="margin: 0; font-size: {style.html_body_font_size}; '
                    f'font-weight: 700;">{esc(str(exp["role"]))}</p>'
                )
                if subtitle:
                    parts.append(
                        f'<p style="margin: 1px 0 4px; font-size: {style.html_meta_font_size}; '
                        f'color: {style.html_meta_color}; font-weight: 500;">'
                        f"{esc(subtitle)}</p>"
                    )
            bullets = exp["bullets"]
            if isinstance(bullets, list) and bullets:
                parts.append(
                    f'<ul style="margin: 0 0 3px; padding-left: 18px; '
                    f'font-size: {style.html_body_font_size};">'
                )
                for bullet in bullets:
                    parts.append(
                        f'<li style="margin-bottom: {style.html_bullet_margin_bottom};">'
                        f"{esc(str(bullet))}</li>"
                    )
                parts.append("</ul>")
            tech = str(exp["technologies"])
            if tech:
                parts.append(
                    f'<p style="margin: 0; font-size: {style.html_meta_font_size}; '
                    f'color: #475569;"><strong>{esc(view.labels["stack"])}</strong> '
                    f"{esc(tech)}</p>"
                )
            parts.append("</div>")
        parts.append("</section>")

    if view.projects:
        parts.append(f"<section>{_section_heading(view.labels['projects'])}")
        for proj in view.projects:
            header = " | ".join(p for p in (str(proj["name"]), str(proj["role"])) if p)
            parts.append(f'<div style="margin-bottom: {style.html_item_margin_bottom};">')
            parts.append(
                f'<p style="margin: 0; font-size: {style.html_body_font_size}; font-weight: 700;">'
                f"{esc(header)}</p>"
            )
            if proj["description"]:
                proj_desc = esc(str(proj["description"]))
                parts.append(
                    f'<p style="margin: 2px 0; font-size: {style.html_body_font_size};">'
                    f"{proj_desc}</p>"
                )
            highlights = proj["highlights"]
            if isinstance(highlights, list) and highlights:
                parts.append(
                    f'<ul style="margin: 0 0 3px; padding-left: 18px; '
                    f'font-size: {style.html_body_font_size};">'
                )
                for item in highlights:
                    parts.append(
                        f'<li style="margin-bottom: {style.html_bullet_margin_bottom};">'
                        f"{esc(str(item))}</li>"
                    )
                parts.append("</ul>")
            if proj["technologies"]:
                parts.append(
                    f'<p style="margin: 0; font-size: {style.html_meta_font_size}; '
                    'color: #475569;">'
                    f"<strong>{esc(view.labels['stack'])}</strong> "
                    f"{esc(str(proj['technologies']))}</p>"
                )
            parts.append("</div>")
        parts.append("</section>")

    if view.education:
        parts.append(f"<section>{_section_heading(view.labels['education'])}")
        for edu in view.education:
            line = " | ".join(p for p in (edu["degree"], edu["institution"], edu["period"]) if p)
            parts.append(
                f'<p style="margin: 2px 0; font-size: {style.html_body_font_size};">{esc(line)}</p>'
            )
        parts.append("</section>")

    if view.certifications:
        parts.append(f"<section>{_section_heading(view.labels['certifications'])}")
        for cert in view.certifications:
            line = " - ".join(p for p in (cert["name"], cert["meta"]) if p)
            parts.append(
                f'<p style="margin: 2px 0; font-size: {style.html_body_font_size};">{esc(line)}</p>'
            )
        parts.append("</section>")

    parts.append("</div>")
    return "\n".join(parts)


def _add_paragraph_border(
    paragraph,
    *,
    side: str,
    color_hex: str,
    size: str = "6",
    space: str = "2",
) -> None:
    """Aplica borda limpa a um paragrafo no DOCX sem tabelas ou elementos graficos."""
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    border = OxmlElement(f"w:{side}")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), size)
    border.set(qn("w:space"), space)
    border.set(qn("w:color"), color_hex)
    p_bdr.append(border)


def build_tailored_resume_docx_bytes(
    content: TailoredContentSchema,
    target_language: str = "pt-BR",
) -> bytes:
    """Gera DOCX ATS-Clean de coluna unica com python-docx."""
    view = _build_normalized_view(content, target_language)
    style = view.style
    accent_color = RGBColor(*style.accent_rgb)
    muted_color = RGBColor(0x47, 0x55, 0x69)

    doc = Document()

    for section in doc.sections:
        section.top_margin = Cm(style.docx_margin_tb_cm)
        section.bottom_margin = Cm(style.docx_margin_tb_cm)
        section.left_margin = Cm(style.docx_margin_lr_cm)
        section.right_margin = Cm(style.docx_margin_lr_cm)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(style.docx_body_pt)
    normal_style.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

    def _style_header_paragraph(paragraph, *, is_last_header: bool) -> None:
        if style.header_centered:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if style.header_accent_bar:
            paragraph.paragraph_format.left_indent = Cm(0.25)
            _add_paragraph_border(
                paragraph,
                side="left",
                color_hex=style.accent_hex,
                size="24",
                space="8",
            )
        if is_last_header:
            _add_paragraph_border(
                paragraph,
                side="bottom",
                color_hex=style.section_rule_hex if style.name != "classic" else "0F172A",
                size="8" if style.name == "classic" else "4",
                space="4",
            )

    has_headline = bool(view.headline)
    has_contact = bool(view.contact_parts)

    name_p = doc.add_paragraph()
    name_p.paragraph_format.space_before = Pt(0)
    name_p.paragraph_format.space_after = Pt(1.5 if style.name == "compact" else 2)
    name_run = name_p.add_run(view.full_name)
    name_run.bold = True
    name_run.font.size = Pt(style.docx_name_pt)
    name_run.font.color.rgb = accent_color
    _style_header_paragraph(name_p, is_last_header=(not has_headline and not has_contact))

    if has_headline:
        hl_p = doc.add_paragraph()
        hl_p.paragraph_format.space_after = Pt(1.5 if style.name == "compact" else 2)
        hl_run = hl_p.add_run(view.headline)
        hl_run.bold = True
        hl_run.font.size = Pt(style.docx_headline_pt)
        hl_run.font.color.rgb = RGBColor(0x33, 0x41, 0x55)
        _style_header_paragraph(hl_p, is_last_header=not has_contact)

    if has_contact:
        contact_p = doc.add_paragraph(" | ".join(view.contact_parts))
        contact_p.paragraph_format.space_after = Pt(4 if style.name == "compact" else 6)
        for run in contact_p.runs:
            run.font.size = Pt(style.docx_contact_pt)
            run.font.color.rgb = muted_color
        _style_header_paragraph(contact_p, is_last_header=True)

    def _add_section_header(title: str) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(style.docx_section_before_pt)
        p.paragraph_format.space_after = Pt(style.docx_section_after_pt)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(title)
        run.bold = True
        run.font.size = Pt(style.docx_section_pt)
        run.font.color.rgb = accent_color
        _add_paragraph_border(
            p,
            side="bottom",
            color_hex=style.section_rule_hex,
            size=style.section_rule_sz,
            space="2",
        )

    if view.summary:
        _add_section_header(view.labels["summary"])
        summary_p = doc.add_paragraph(view.summary)
        summary_p.paragraph_format.space_after = Pt(2 if style.name == "compact" else 4)

    if view.skill_rows:
        _add_section_header(view.labels["skills"])
        for label, value in view.skill_rows:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(1 if style.name == "compact" else 2)
            r_label = p.add_run(f"{label}: ")
            r_label.bold = True
            p.add_run(value)

    if view.experiences:
        _add_section_header(view.labels["experience"])
        for exp in view.experiences:
            subtitle = " | ".join(
                p for p in (str(exp["company"]), str(exp["location"]), str(exp["period"])) if p
            )
            title_p = doc.add_paragraph()
            title_p.paragraph_format.space_before = Pt(style.docx_item_before_pt)
            title_p.paragraph_format.space_after = Pt(1)
            title_p.paragraph_format.keep_with_next = True
            r_role = title_p.add_run(str(exp["role"]))
            r_role.bold = True
            r_role.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

            if style.inline_exp_header and subtitle:
                r_sub = title_p.add_run(f" — {subtitle}")
                r_sub.font.size = Pt(style.docx_meta_pt)
                r_sub.font.color.rgb = muted_color
            elif subtitle:
                sub_p = doc.add_paragraph(subtitle)
                sub_p.paragraph_format.space_after = Pt(2)
                sub_p.paragraph_format.keep_with_next = True
                for r in sub_p.runs:
                    r.font.size = Pt(style.docx_meta_pt)
                    r.font.color.rgb = accent_color if style.name == "modern" else muted_color

            bullets = exp["bullets"]
            if isinstance(bullets, list):
                for bullet in bullets:
                    bp = doc.add_paragraph(style="List Bullet")
                    bp.paragraph_format.space_after = Pt(style.docx_bullet_after_pt)
                    bp.add_run(str(bullet))

            tech = str(exp["technologies"])
            if tech:
                tp = doc.add_paragraph()
                tp.paragraph_format.space_after = Pt(1.5 if style.name == "compact" else 3)
                rl = tp.add_run(f"{view.labels['stack']} ")
                rl.bold = True
                rl.font.size = Pt(style.docx_meta_pt)
                rv = tp.add_run(tech)
                rv.font.size = Pt(style.docx_meta_pt)
                rv.font.color.rgb = muted_color

    if view.projects:
        _add_section_header(view.labels["projects"])
        for proj in view.projects:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(1)
            header = " | ".join(p_val for p_val in (str(proj["name"]), str(proj["role"])) if p_val)
            r_h = p.add_run(header)
            r_h.bold = True
            if proj["description"]:
                dp = doc.add_paragraph(str(proj["description"]))
                dp.paragraph_format.space_after = Pt(1)
            highlights = proj["highlights"]
            if isinstance(highlights, list):
                for item in highlights:
                    hp = doc.add_paragraph(style="List Bullet")
                    hp.paragraph_format.space_after = Pt(style.docx_bullet_after_pt)
                    hp.add_run(str(item))
            if proj["technologies"]:
                tp = doc.add_paragraph(f"{view.labels['stack']} {proj['technologies']}")
                tp.paragraph_format.space_after = Pt(2)
                for r in tp.runs:
                    r.font.size = Pt(style.docx_meta_pt)
                    r.font.color.rgb = muted_color

    if view.education:
        _add_section_header(view.labels["education"])
        for edu in view.education:
            line = " | ".join(p for p in (edu["degree"], edu["institution"], edu["period"]) if p)
            ep = doc.add_paragraph(line)
            ep.paragraph_format.space_after = Pt(1 if style.name == "compact" else 2)

    if view.certifications:
        _add_section_header(view.labels["certifications"])
        for cert in view.certifications:
            line = " - ".join(p for p in (cert["name"], cert["meta"]) if p)
            cp = doc.add_paragraph(line)
            cp.paragraph_format.space_after = Pt(1 if style.name == "compact" else 2)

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
    style = view.style
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_margins(style.pdf_margin_lr, style.pdf_margin_tb, style.pdf_margin_lr)
    pdf.set_auto_page_break(auto=True, margin=style.pdf_margin_tb)
    pdf.add_page()

    font_family, unicode_ready = _configure_pdf_fonts(pdf)
    orig_left_margin = pdf.l_margin
    content_width = pdf.w - orig_left_margin - pdf.r_margin
    header_align = "C" if style.header_centered else "L"

    def _safe(value: str) -> str:
        return _pdf_text(value, unicode_ready)

    def _section(title: str) -> None:
        pdf.ln(style.pdf_section_ln)
        pdf.set_font(font_family, "B", style.pdf_section_size)
        pdf.set_text_color(*style.accent_rgb)
        pdf.cell(content_width, 5.5, _safe(title), new_x="LMARGIN", new_y="NEXT")
        y = pdf.get_y()
        pdf.set_draw_color(*style.section_rule_rgb)
        pdf.line(orig_left_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(1.5 if style.name == "compact" else 2.0)

    header_start_y = pdf.get_y()
    header_width = content_width
    if style.header_accent_bar:
        pdf.set_left_margin(orig_left_margin + 4.0)
        pdf.set_x(orig_left_margin + 4.0)
        header_width = content_width - 4.0

    pdf.set_font(font_family, "B", style.pdf_name_size)
    pdf.set_text_color(*style.accent_rgb)
    pdf.multi_cell(header_width, 6.5, _safe(view.full_name), align=header_align)

    if view.headline:
        pdf.set_font(font_family, "B", style.pdf_headline_size)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(header_width, 5.0, _safe(view.headline), align=header_align)

    if view.contact_parts:
        pdf.set_font(font_family, "", style.pdf_contact_size)
        pdf.set_text_color(71, 85, 105)
        pdf.multi_cell(
            header_width,
            4.3 if style.name == "compact" else 4.8,
            _safe(" | ".join(view.contact_parts)),
            align=header_align,
        )

    header_end_y = pdf.get_y()
    if style.header_accent_bar:
        pdf.set_left_margin(orig_left_margin)
        pdf.set_x(orig_left_margin)
        pdf.set_fill_color(*style.accent_rgb)
        pdf.rect(
            orig_left_margin,
            header_start_y,
            1.3,
            max(4.0, header_end_y - header_start_y),
            style="F",
        )
        pdf.ln(1.5)
        pdf.set_draw_color(219, 228, 239)
        pdf.line(orig_left_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    else:
        pdf.ln(1.2)
        pdf.set_draw_color(*style.accent_rgb)
        pdf.line(orig_left_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())

    if view.summary:
        _section(view.labels["summary"])
        pdf.set_font(font_family, "", style.pdf_body_size)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(content_width, style.pdf_line_height, _safe(view.summary))

    if view.skill_rows:
        _section(view.labels["skills"])
        for label, value in view.skill_rows:
            pdf.set_font(font_family, "B", style.pdf_body_size - 0.3)
            pdf.set_text_color(15, 23, 42)
            pdf.write(style.pdf_line_height, _safe(f"{label}: "))
            pdf.set_font(font_family, "", style.pdf_body_size - 0.3)
            pdf.set_text_color(30, 41, 59)
            pdf.multi_cell(0, style.pdf_line_height, _safe(value), new_x="LMARGIN", new_y="NEXT")

    if view.experiences:
        _section(view.labels["experience"])
        for exp in view.experiences:
            subtitle = " | ".join(
                p for p in (str(exp["company"]), str(exp["location"]), str(exp["period"])) if p
            )
            if style.inline_exp_header and subtitle:
                pdf.set_font(font_family, "B", style.pdf_body_size)
                pdf.set_text_color(15, 23, 42)
                pdf.write(style.pdf_line_height, _safe(f"{exp['role']} "))
                pdf.set_font(font_family, "I", style.pdf_meta_size)
                pdf.set_text_color(71, 85, 105)
                pdf.write(style.pdf_line_height, _safe(f"— {subtitle}"))
                pdf.ln(style.pdf_line_height)
            else:
                pdf.set_font(font_family, "B", style.pdf_body_size + 0.5)
                pdf.set_text_color(15, 23, 42)
                pdf.multi_cell(content_width, 5.0, _safe(str(exp["role"])))

                if subtitle:
                    pdf.set_font(font_family, "I", style.pdf_meta_size)
                    if style.name == "modern":
                        pdf.set_text_color(*style.accent_rgb)
                    else:
                        pdf.set_text_color(71, 85, 105)
                    pdf.multi_cell(content_width, 4.5, _safe(subtitle))

            bullets = exp["bullets"]
            if isinstance(bullets, list):
                pdf.set_font(font_family, "", style.pdf_body_size)
                pdf.set_text_color(30, 41, 59)
                for bullet in bullets:
                    pdf.set_x(orig_left_margin + 3)
                    pdf.multi_cell(
                        content_width - 3,
                        style.pdf_line_height,
                        _safe(f"- {bullet}"),
                    )

            tech = str(exp["technologies"])
            if tech:
                pdf.set_font(font_family, "", style.pdf_meta_size)
                pdf.set_text_color(71, 85, 105)
                pdf.multi_cell(
                    content_width,
                    style.pdf_line_height - 0.3,
                    _safe(f"{view.labels['stack']} {tech}"),
                )
            pdf.ln(style.pdf_item_ln)

    if view.projects:
        _section(view.labels["projects"])
        for proj in view.projects:
            header = " | ".join(p for p in (str(proj["name"]), str(proj["role"])) if p)
            pdf.set_font(font_family, "B", style.pdf_body_size)
            pdf.set_text_color(15, 23, 42)
            pdf.multi_cell(content_width, style.pdf_line_height, _safe(header))
            if proj["description"]:
                pdf.set_font(font_family, "", style.pdf_body_size - 0.2)
                pdf.set_text_color(30, 41, 59)
                pdf.multi_cell(
                    content_width,
                    style.pdf_line_height,
                    _safe(str(proj["description"])),
                )
            highlights = proj["highlights"]
            if isinstance(highlights, list):
                pdf.set_font(font_family, "", style.pdf_body_size - 0.2)
                pdf.set_text_color(30, 41, 59)
                for item in highlights:
                    pdf.set_x(orig_left_margin + 3)
                    pdf.multi_cell(
                        content_width - 3,
                        style.pdf_line_height,
                        _safe(f"- {item}"),
                    )
            if proj["technologies"]:
                pdf.set_font(font_family, "", style.pdf_meta_size)
                pdf.set_text_color(71, 85, 105)
                pdf.multi_cell(
                    content_width,
                    style.pdf_line_height - 0.3,
                    _safe(f"{view.labels['stack']} {proj['technologies']}"),
                )
            pdf.ln(style.pdf_item_ln)

    if view.education:
        _section(view.labels["education"])
        pdf.set_font(font_family, "", style.pdf_body_size)
        pdf.set_text_color(30, 41, 59)
        for edu in view.education:
            line = " | ".join(p for p in (edu["degree"], edu["institution"], edu["period"]) if p)
            pdf.multi_cell(content_width, style.pdf_line_height, _safe(line))

    if view.certifications:
        _section(view.labels["certifications"])
        pdf.set_font(font_family, "", style.pdf_body_size)
        pdf.set_text_color(30, 41, 59)
        for cert in view.certifications:
            line = " - ".join(p for p in (cert["name"], cert["meta"]) if p)
            pdf.multi_cell(content_width, style.pdf_line_height, _safe(line))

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
