"""Exportacao central dos modelos ORM para descoberta automatica do Alembic."""

from app.models.application import Application
from app.models.base import Base
from app.models.email_event import EmailEvent
from app.models.enums import ApplicationStatus, JobSource, WorkModel
from app.models.job_posting import JobPosting
from app.models.master_profile import MasterProfile
from app.models.tailored_resume import TailoredResume

__all__ = [
    "Application",
    "ApplicationStatus",
    "Base",
    "EmailEvent",
    "JobPosting",
    "JobSource",
    "MasterProfile",
    "TailoredResume",
    "WorkModel",
]
