"""Enumeracoes canonicas compartilhadas pelos modelos do banco."""

from enum import StrEnum


class JobSource(StrEnum):
    """Origem da vaga coletada ou cadastrada manualmente."""

    LINKEDIN = "LINKEDIN"
    GUPY = "GUPY"
    INDEED = "INDEED"
    GLASSDOOR = "GLASSDOOR"
    PROGRAMATHOR = "PROGRAMATHOR"
    VAGAS_COM = "VAGAS_COM"
    INHIRE = "INHIRE"
    MANUAL_URL = "MANUAL_URL"


class WorkModel(StrEnum):
    """Modalidade de trabalho da vaga."""

    REMOTE = "REMOTE"
    HYBRID = "HYBRID"
    ONSITE = "ONSITE"
    UNSPECIFIED = "UNSPECIFIED"


class ApplicationStatus(StrEnum):
    """Etapas do funil Kanban de candidaturas."""

    SAVED = "SAVED"
    TAILORING = "TAILORING"
    APPLIED = "APPLIED"
    SCREENING = "SCREENING"
    TECHNICAL_TEST = "TECHNICAL_TEST"
    INTERVIEW = "INTERVIEW"
    OFFER = "OFFER"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"
