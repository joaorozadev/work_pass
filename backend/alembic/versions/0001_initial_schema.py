"""Migracao inicial com as 5 tabelas canonicas e extensao pgvector.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-13 19:55:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

job_source_enum = postgresql.ENUM(
    "LINKEDIN",
    "GUPY",
    "INDEED",
    "GLASSDOOR",
    "PROGRAMATHOR",
    "VAGAS_COM",
    "INHIRE",
    "MANUAL_URL",
    name="job_source_enum",
    create_type=False,
)

work_model_enum = postgresql.ENUM(
    "REMOTE",
    "HYBRID",
    "ONSITE",
    "UNSPECIFIED",
    name="work_model_enum",
    create_type=False,
)

application_status_enum = postgresql.ENUM(
    "SAVED",
    "TAILORING",
    "APPLIED",
    "SCREENING",
    "TECHNICAL_TEST",
    "INTERVIEW",
    "OFFER",
    "REJECTED",
    "WITHDRAWN",
    name="application_status_enum",
    create_type=False,
)


def upgrade() -> None:
    """Cria extensao vector, enumeracoes e as 5 tabelas canonicas."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    bind = op.get_bind()
    job_source_enum.create(bind, checkfirst=True)
    work_model_enum.create(bind, checkfirst=True)
    application_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "master_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("profile_name", sa.String(length=120), nullable=False),
        sa.Column("target_role", sa.String(length=160), nullable=True),
        sa.Column(
            "is_default",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=60), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=False),
        sa.Column("linkedin_url", sa.String(length=500), nullable=True),
        sa.Column("github_url", sa.String(length=500), nullable=True),
        sa.Column("portfolio_url", sa.String(length=500), nullable=True),
        sa.Column(
            "base_summary",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.Column(
            "experiences",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "education",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "skills",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "projects",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "certifications",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_master_profiles_profile_name",
        "master_profiles",
        ["profile_name"],
        unique=True,
    )
    op.create_index(
        "uq_master_profiles_single_default",
        "master_profiles",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default IS TRUE"),
    )

    op.create_table(
        "job_postings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("dedup_hash", sa.String(length=64), nullable=False),
        sa.Column("source", job_source_enum, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column(
            "work_model",
            work_model_enum,
            server_default=sa.text("'UNSPECIFIED'"),
            nullable=False,
        ),
        sa.Column("seniority", sa.String(length=80), nullable=True),
        sa.Column("salary_range", sa.String(length=160), nullable=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("description_raw", sa.Text(), nullable=False),
        sa.Column(
            "extracted_keywords",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "ats_score",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "ats_breakdown",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "is_hidden",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_job_postings_company_name",
        "job_postings",
        ["company_name"],
        unique=False,
    )
    op.create_index(
        "ix_job_postings_dedup_hash",
        "job_postings",
        ["dedup_hash"],
        unique=True,
    )
    op.create_index(
        "ix_job_postings_external_id",
        "job_postings",
        ["external_id"],
        unique=False,
    )
    op.create_index(
        "ix_job_postings_extracted_keywords_gin",
        "job_postings",
        ["extracted_keywords"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_index(
        "ix_job_postings_fulltext_pt",
        "job_postings",
        [
            sa.text(
                "to_tsvector('portuguese', coalesce(title, '') || ' ' "
                "|| coalesce(description_raw, ''))"
            )
        ],
        unique=False,
        postgresql_using="gin",
    )

    op.create_table(
        "applications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("role_title", sa.String(length=255), nullable=False),
        sa.Column("job_url", sa.Text(), nullable=True),
        sa.Column("platform", sa.String(length=100), nullable=True),
        sa.Column(
            "status",
            application_status_enum,
            server_default=sa.text("'SAVED'"),
            nullable=False,
        ),
        sa.Column(
            "board_position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_status_change_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("next_action_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["job_posting_id"],
            ["job_postings.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_applications_company_name",
        "applications",
        ["company_name"],
        unique=False,
    )
    op.create_index(
        "ix_applications_job_posting_id",
        "applications",
        ["job_posting_id"],
        unique=False,
    )

    op.create_table(
        "tailored_resumes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("master_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_posting_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ats_score_before", sa.Integer(), nullable=False),
        sa.Column("ats_score_after", sa.Integer(), nullable=False),
        sa.Column(
            "tailored_content",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("recruiter_pitch", sa.Text(), nullable=True),
        sa.Column("why_company_answer", sa.Text(), nullable=True),
        sa.Column("pdf_path", sa.String(length=500), nullable=True),
        sa.Column("docx_path", sa.String(length=500), nullable=True),
        sa.Column("llm_provider_used", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_posting_id"],
            ["job_postings.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["master_profile_id"],
            ["master_profiles.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_tailored_resumes_application_id",
        "tailored_resumes",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        "ix_tailored_resumes_job_posting_id",
        "tailored_resumes",
        ["job_posting_id"],
        unique=False,
    )
    op.create_index(
        "ix_tailored_resumes_master_profile_id",
        "tailored_resumes",
        ["master_profile_id"],
        unique=False,
    )

    op.create_table(
        "email_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("message_uid", sa.String(length=255), nullable=False),
        sa.Column("sender_email", sa.String(length=255), nullable=False),
        sa.Column("sender_name", sa.String(length=255), nullable=True),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("detected_status", application_status_enum, nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column(
            "extracted_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_email_events_application_id",
        "email_events",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        "ix_email_events_message_uid",
        "email_events",
        ["message_uid"],
        unique=True,
    )


def downgrade() -> None:
    """Remove as tabelas canonicas e enumeracoes."""
    op.drop_index("ix_email_events_message_uid", table_name="email_events")
    op.drop_index("ix_email_events_application_id", table_name="email_events")
    op.drop_table("email_events")

    op.drop_index("ix_tailored_resumes_master_profile_id", table_name="tailored_resumes")
    op.drop_index("ix_tailored_resumes_job_posting_id", table_name="tailored_resumes")
    op.drop_index("ix_tailored_resumes_application_id", table_name="tailored_resumes")
    op.drop_table("tailored_resumes")

    op.drop_index("ix_applications_job_posting_id", table_name="applications")
    op.drop_index("ix_applications_company_name", table_name="applications")
    op.drop_table("applications")

    op.drop_index("ix_job_postings_fulltext_pt", table_name="job_postings")
    op.drop_index("ix_job_postings_extracted_keywords_gin", table_name="job_postings")
    op.drop_index("ix_job_postings_external_id", table_name="job_postings")
    op.drop_index("ix_job_postings_dedup_hash", table_name="job_postings")
    op.drop_index("ix_job_postings_company_name", table_name="job_postings")
    op.drop_table("job_postings")

    op.drop_index("uq_master_profiles_single_default", table_name="master_profiles")
    op.drop_index("ix_master_profiles_profile_name", table_name="master_profiles")
    op.drop_table("master_profiles")

    bind = op.get_bind()
    application_status_enum.drop(bind, checkfirst=True)
    work_model_enum.drop(bind, checkfirst=True)
    job_source_enum.drop(bind, checkfirst=True)
