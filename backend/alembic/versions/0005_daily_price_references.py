"""Preserve raw price rows and versioned daily derivations.

Revision ID: 0005_daily_price_references
Revises: 0004_catalog_provenance
"""

import sqlalchemy as sa

from alembic import op

revision = "0005_daily_price_references"
down_revision = "0004_catalog_provenance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "price_source_rows",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("dataset", sa.String(40), nullable=False),
        sa.Column("agency", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.UniqueConstraint("source", "content_hash", name="uq_price_source_row"),
    )
    op.create_table(
        "daily_price_references",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False, unique=True),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("dataset", sa.String(40), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("price_id", sa.Integer(), nullable=False, unique=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["price_id"], ["ingredient_prices.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("kind IN ('retail', 'wholesale')", name="ck_reference_kind"),
    )


def downgrade() -> None:
    op.drop_table("daily_price_references")
    op.drop_table("price_source_rows")
