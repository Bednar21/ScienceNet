"""Tłumaczenia maszynowe opisów źródłowych NASA (pamięć w SQLite).

Revision ID: 0002_translations
Revises: 0001_initial
Create Date: 2026-12-17
"""

import sqlalchemy as sa

from alembic import op

revision = "0002_translations"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "translations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("source_lang", sa.String(8), nullable=False),
        sa.Column("target_lang", sa.String(8), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_translations"),
        sa.UniqueConstraint(
            "source_hash", "source_lang", "target_lang", name="uq_translations_source_hash"
        ),
    )


def downgrade() -> None:
    op.drop_table("translations")
