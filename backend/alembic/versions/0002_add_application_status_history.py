"""Adiciona coluna JSONB status_history em applications para rastrear movimentacoes.

Revision ID: 0002_app_status_history
Revises: 0001_initial_schema
Create Date: 2026-11-13 21:55:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_app_status_history"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Adiciona status_history JSONB com default '[]'::jsonb em applications."""
    op.add_column(
        "applications",
        sa.Column(
            "status_history",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove status_history de applications."""
    op.drop_column("applications", "status_history")
