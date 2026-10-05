"""Stage recipe sources and immutable official price observations

Revision ID: 0004_catalog_provenance
Revises: 0003_customer_preferences
Create Date: 2026-10-05 15:08:33.970268
"""

import sqlalchemy as sa

from alembic import op

revision = "0004_catalog_provenance"
down_revision = "0003_customer_preferences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "imported_recipes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("external_id", sa.String(length=80), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("recipe_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["recipe_id"], ["recipes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("recipe_id"),
        sa.UniqueConstraint("source", "external_id", name="uq_recipe_source_id"),
    )
    op.create_table(
        "price_observations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("canonical", sa.String(length=120), nullable=False),
        sa.Column("original_product", sa.String(length=200), nullable=False),
        sa.Column("source_product_code", sa.String(length=80), nullable=False),
        sa.Column("source_market_code", sa.String(length=80), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("agency", sa.String(length=200), nullable=False),
        sa.Column("dataset", sa.String(length=40), nullable=False),
        sa.Column("location", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("source_quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("source_unit", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("price_id", sa.Integer(), nullable=True),
        sa.CheckConstraint("price > 0", name="ck_observation_price_positive"),
        sa.CheckConstraint("quantity > 0 AND source_quantity > 0", name="ck_observation_quantity"),
        sa.CheckConstraint("kind IN ('retail', 'wholesale')", name="ck_observation_kind"),
        sa.CheckConstraint("currency = 'TWD' AND unit = 'g'", name="ck_observation_currency_unit"),
        sa.ForeignKeyConstraint(["price_id"], ["ingredient_prices.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("fingerprint"),
        sa.UniqueConstraint("price_id"),
    )


def downgrade() -> None:
    op.drop_table("price_observations")
    op.drop_table("imported_recipes")
