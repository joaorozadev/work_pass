"""Schemas Pydantic v2 para os Perfis Mestres (MasterProfile)."""

import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _dedup_clean_list(items: list[str]) -> list[str]:
    """Remove espacos extras, itens vazios e duplicados preservando a ordem."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in items:
        value = raw.strip()
        if not value:
            continue
        key = value.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(value)
    return cleaned


def _normalize_optional_url(value: str | None) -> str | None:
    """Normaliza URL opcional vazia para None e valida esquema basico."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if not stripped.startswith(("http://", "https://")):
        stripped = f"https://{stripped}"
    return stripped


class ExperienceItem(BaseModel):
    """Experiencia profissional real registrada no Perfil Mestre."""

    model_config = ConfigDict(str_strip_whitespace=True)

    company: str = Field(min_length=1, max_length=160)
    role: str = Field(min_length=1, max_length=160)
    start_date: str = Field(min_length=1, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    is_current: bool = False
    location: str | None = Field(default=None, max_length=160)
    technologies: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)

    @field_validator("technologies", "bullets")
    @classmethod
    def clean_string_lists(cls, value: list[str]) -> list[str]:
        return _dedup_clean_list(value)

    @model_validator(mode="after")
    def sync_current_end_date(self) -> "ExperienceItem":
        if self.is_current:
            self.end_date = None
        elif self.end_date == "":
            self.end_date = None
        return self


class EducationItem(BaseModel):
    """Formacao academica registrada no Perfil Mestre."""

    model_config = ConfigDict(str_strip_whitespace=True)

    institution: str = Field(min_length=1, max_length=200)
    degree: str = Field(min_length=1, max_length=160)
    field: str = Field(default="", max_length=160)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)


class SkillsGroup(BaseModel):
    """Competencias tecnicas e idiomas agrupados por categoria."""

    model_config = ConfigDict(str_strip_whitespace=True)

    languages: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    databases: list[str] = Field(default_factory=list)
    devops: list[str] = Field(default_factory=list)
    tools: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    languages_spoken: list[str] = Field(default_factory=list)

    @field_validator(
        "languages",
        "frameworks",
        "databases",
        "devops",
        "tools",
        "soft_skills",
        "languages_spoken",
    )
    @classmethod
    def clean_skill_bucket(cls, value: list[str]) -> list[str]:
        return _dedup_clean_list(value)


class ProjectItem(BaseModel):
    """Projeto relevante com stack tecnica e resultados reais."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=160)
    role: str | None = Field(default=None, max_length=120)
    url: str | None = Field(default=None, max_length=500)
    technologies: list[str] = Field(default_factory=list)
    description: str = ""
    highlights: list[str] = Field(default_factory=list)

    @field_validator("url")
    @classmethod
    def validate_project_url(cls, value: str | None) -> str | None:
        return _normalize_optional_url(value)

    @field_validator("technologies", "highlights")
    @classmethod
    def clean_project_lists(cls, value: list[str]) -> list[str]:
        return _dedup_clean_list(value)


class CertificationItem(BaseModel):
    """Certificacao ou curso relevante concluido pelo candidato."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    issuer: str = Field(default="", max_length=160)
    issue_date: str | None = Field(default=None, max_length=40)
    credential_url: str | None = Field(default=None, max_length=500)

    @field_validator("credential_url")
    @classmethod
    def validate_credential_url(cls, value: str | None) -> str | None:
        return _normalize_optional_url(value)


class MasterProfileBase(BaseModel):
    """Campos canonicos compartilhados para criacao e leitura de Perfil Mestre."""

    model_config = ConfigDict(str_strip_whitespace=True)

    profile_name: str = Field(min_length=1, max_length=120)
    target_role: str | None = Field(default=None, max_length=160)
    is_default: bool = False

    full_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=255)
    phone: str = Field(min_length=1, max_length=60)
    location: str = Field(min_length=1, max_length=160)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    base_summary: str = ""

    experiences: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    skills: SkillsGroup = Field(default_factory=SkillsGroup)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError("Informe um endereco de e-mail valido.")
        return normalized

    @field_validator("linkedin_url", "github_url", "portfolio_url")
    @classmethod
    def validate_profile_urls(cls, value: str | None) -> str | None:
        return _normalize_optional_url(value)

    @field_validator("target_role")
    @classmethod
    def normalize_target_role(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value.strip()


class MasterProfileCreate(MasterProfileBase):
    """Payload para criar ou substituir completamente um Perfil Mestre."""


class MasterProfileUpdate(BaseModel):
    """Payload para atualizacao parcial de um Perfil Mestre."""

    model_config = ConfigDict(str_strip_whitespace=True)

    _NON_NULLABLE_FIELDS = frozenset(
        {
            "profile_name",
            "is_default",
            "full_name",
            "email",
            "phone",
            "location",
            "base_summary",
            "experiences",
            "education",
            "skills",
            "projects",
            "certifications",
        }
    )

    profile_name: str | None = Field(default=None, min_length=1, max_length=120)
    target_role: str | None = Field(default=None, max_length=160)
    is_default: bool | None = None

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    phone: str | None = Field(default=None, min_length=1, max_length=60)
    location: str | None = Field(default=None, min_length=1, max_length=160)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    base_summary: str | None = None

    experiences: list[ExperienceItem] | None = None
    education: list[EducationItem] | None = None
    skills: SkillsGroup | None = None
    projects: list[ProjectItem] | None = None
    certifications: list[CertificationItem] | None = None

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError("Informe um endereco de e-mail valido.")
        return normalized

    @field_validator("linkedin_url", "github_url", "portfolio_url")
    @classmethod
    def validate_profile_urls(cls, value: str | None) -> str | None:
        return _normalize_optional_url(value)

    @field_validator("target_role")
    @classmethod
    def normalize_target_role(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return value.strip()

    @model_validator(mode="after")
    def reject_null_on_required_fields(self) -> "MasterProfileUpdate":
        for field_name in self._NON_NULLABLE_FIELDS:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"O campo '{field_name}' nao pode ser nulo.")
        return self


class MasterProfileRead(MasterProfileBase):
    """Representacao completa de leitura de um Perfil Mestre."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    @field_validator("skills", mode="before")
    @classmethod
    def coerce_empty_skills(cls, value: Any) -> Any:
        if value is None or value == {}:
            return SkillsGroup()
        return value


class MasterProfileImportPreview(BaseModel):
    """Rascunho estruturado retornado pelo importador deterministico de PDF/DOCX."""

    profile_draft: MasterProfileCreate
    raw_text_preview: str
    warnings: list[str] = Field(default_factory=list)
    detected_sections: list[str] = Field(default_factory=list)


class MasterProfileBackupBundle(BaseModel):
    """Pacote JSON versionado para exportacao e restauracao local de Perfis Mestres."""

    schema_version: Literal[1] = 1
    exported_at: datetime
    profiles: list[MasterProfileCreate] = Field(default_factory=list)


class MasterProfileImportJsonResult(BaseModel):
    """Resultado da importacao de backup JSON de Perfis Mestres."""

    imported_count: int = Field(ge=0)
    profiles: list[MasterProfileRead] = Field(default_factory=list)
    renamed_profiles: list[str] = Field(default_factory=list)
