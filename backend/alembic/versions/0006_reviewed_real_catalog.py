"""Preserve unknown source amounts and metadata; separate active catalog/fixtures.

Revision ID: 0006_reviewed_real_catalog
Revises: 0005_daily_price_references
"""

import sqlalchemy as sa

from alembic import op

revision = "0006_reviewed_real_catalog"
down_revision = "0005_daily_price_references"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("recipes") as batch:
        batch.alter_column("prep_minutes", existing_type=sa.Integer(), nullable=True)
        batch.alter_column("servings", existing_type=sa.Integer(), nullable=True)
        batch.add_column(
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())
        )
    with op.batch_alter_table("recipe_ingredients") as batch:
        batch.alter_column("quantity", existing_type=sa.Numeric(12, 3), nullable=True)
        batch.add_column(sa.Column("source_measure", sa.Text(), nullable=True))


def downgrade():
    # Never manufacture quantities/yields or silently lose active records.
    connection = op.get_bind()
    if (
        connection.execute(
            sa.text(
                "SELECT COUNT(*) FROM recipes WHERE prep_minutes IS NULL "
                "OR servings IS NULL OR is_active = false"
            )
        ).scalar()
        or connection.execute(
            sa.text(
                "SELECT COUNT(*) FROM recipe_ingredients WHERE quantity IS NULL "
                "OR source_measure IS NOT NULL"
            )
        ).scalar()
    ):
        raise ValueError("Reviewed catalog must be explicitly retired before reverting its schema")
    with op.batch_alter_table("recipe_ingredients") as batch:
        batch.drop_column("source_measure")
        batch.alter_column("quantity", existing_type=sa.Numeric(12, 3), nullable=False)
    with op.batch_alter_table("recipes") as batch:
        batch.drop_column("is_active")
        batch.alter_column("servings", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("prep_minutes", existing_type=sa.Integer(), nullable=False)
