"""Modelo ORM para a tabela canonica tailored_resumes."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utc_now

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.job_posting import JobPosting
    from app.models.master_profile import MasterProfile


class TailoredResume(Base):
    """Versao de curriculo adaptada sem alucinacao para uma vaga especifica."""

    __tablename__ = "tailored_resumes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    master_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("master_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_posting_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_postings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ats_score_before: Mapped[int] = mapped_column(Integer, nullable=False)
    ats_score_after: Mapped[int] = mapped_column(Integer, nullable=False)
    tailored_content: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    initial_tailored_content: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    recruiter_pitch: Mapped[str | None] = mapped_column(Text, nullable=True)
    why_company_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    docx_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    llm_provider_used: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    master_profile: Mapped["MasterProfile | None"] = relationship(
        back_populates="tailored_resumes",
        lazy="raise",
    )
    application: Mapped["Application"] = relationship(
        back_populates="tailored_resumes",
        lazy="raise",
    )
    job_posting: Mapped["JobPosting | None"] = relationship(
        back_populates="tailored_resumes",
        lazy="raise",
    )
