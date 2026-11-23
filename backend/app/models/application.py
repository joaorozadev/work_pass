"""Modelo ORM para a tabela canonica applications."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utc_now
from app.models.enums import ApplicationStatus

if TYPE_CHECKING:
    from app.models.email_event import EmailEvent
    from app.models.job_posting import JobPosting
    from app.models.master_profile import MasterProfile
    from app.models.tailored_resume import TailoredResume


class Application(Base):
    """Card de candidatura acompanhada no painel Kanban."""

    __tablename__ = "applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_posting_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_postings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    master_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("master_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    role_title: Mapped[str] = mapped_column(String(255), nullable=False)
    job_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    platform: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, name="application_status_enum"),
        nullable=False,
        default=ApplicationStatus.SAVED,
        server_default=text("'SAVED'"),
    )
    board_position: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    last_status_change_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    next_action_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_history: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    interview_prep: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    job_posting: Mapped["JobPosting | None"] = relationship(
        back_populates="applications",
        lazy="raise",
    )
    master_profile: Mapped["MasterProfile | None"] = relationship(
        back_populates="applications",
        lazy="raise",
    )
    tailored_resumes: Mapped[list["TailoredResume"]] = relationship(
        back_populates="application",
        lazy="raise",
        cascade="all, delete-orphan",
    )
    email_events: Mapped[list["EmailEvent"]] = relationship(
        back_populates="application",
        lazy="raise",
        cascade="all, delete-orphan",
    )
