"""Adiciona vinculo opcional de perfil e entrevista em applications e snapshot inicial em CVs.

Revision ID: 0003_release_enhancements
Revises: 0002_app_status_history
Create Date: 2026-11-23 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_release_enhancements"
down_revision: str | Sequence[str] | None = "0002_app_status_history"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Adiciona colunas aditivas em applications e tailored_resumes."""
    op.add_column(
        "applications",
        sa.Column("master_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_applications_master_profile_id",
        "applications",
        "master_profiles",
        ["master_profile_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_applications_master_profile_id",
        "applications",
        ["master_profile_id"],
        unique=False,
    )
    op.add_column(
        "applications",
        sa.Column(
            "interview_prep",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "tailored_resumes",
        sa.Column(
            "initial_tailored_content",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    """Remove colunas e indices adicionados pela revisao 0003."""
    op.drop_column("tailored_resumes", "initial_tailored_content")
    op.drop_column("applications", "interview_prep")
    op.drop_index("ix_applications_master_profile_id", table_name="applications")
    op.drop_constraint(
        "fk_applications_master_profile_id",
        "applications",
        type_="foreignkey",
    )
    op.drop_column("applications", "master_profile_id")
