"""Modelo ORM para a tabela canonica job_postings."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Enum, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utc_now
from app.models.enums import JobSource, WorkModel

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.tailored_resume import TailoredResume


class JobPosting(Base):
    """Vaga coletada nos portais BR ou capturada manualmente."""

    __tablename__ = "job_postings"
    __table_args__ = (
        Index(
            "ix_job_postings_extracted_keywords_gin",
            "extracted_keywords",
            postgresql_using="gin",
        ),
        Index(
            "ix_job_postings_fulltext_pt",
            text(
                "to_tsvector('portuguese', coalesce(title, '') || ' ' "
                "|| coalesce(description_raw, ''))"
            ),
            postgresql_using="gin",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    dedup_hash: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    source: Mapped[JobSource] = mapped_column(
        Enum(JobSource, name="job_source_enum"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    work_model: Mapped[WorkModel] = mapped_column(
        Enum(WorkModel, name="work_model_enum"),
        nullable=False,
        default=WorkModel.UNSPECIFIED,
        server_default=text("'UNSPECIFIED'"),
    )
    seniority: Mapped[str | None] = mapped_column(String(80), nullable=True)
    salary_range: Mapped[str | None] = mapped_column(String(160), nullable=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    description_raw: Mapped[str] = mapped_column(Text, nullable=False)

    extracted_keywords: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    ats_score: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    ats_breakdown: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    is_hidden: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )

    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    applications: Mapped[list["Application"]] = relationship(
        back_populates="job_posting",
        lazy="raise",
        passive_deletes=True,
    )
    tailored_resumes: Mapped[list["TailoredResume"]] = relationship(
        back_populates="job_posting",
        lazy="raise",
        passive_deletes=True,
    )
