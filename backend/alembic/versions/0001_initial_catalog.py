"""Initial Phase 1 recipe catalog schema.

Revision ID: 0001_initial_catalog
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_catalog"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "recipes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("prep_minutes", sa.Integer(), nullable=False),
        sa.Column("servings", sa.Integer(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("cuisine", sa.String(length=80), nullable=True),
        sa.Column("source", sa.String(length=300), nullable=True),
        sa.CheckConstraint("prep_minutes >= 0", name="ck_recipes_prep_minutes_nonnegative"),
        sa.CheckConstraint("servings > 0", name="ck_recipes_servings_positive"),
    )
    op.create_table(
        "ingredients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("normalized_name", sa.String(length=120), nullable=False),
    )
    op.create_index(
        "ix_ingredients_normalized_name", "ingredients", ["normalized_name"], unique=True
    )
    op.create_table(
        "recipe_ingredients",
        sa.Column(
            "recipe_id",
            sa.Integer(),
            sa.ForeignKey("recipes.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "ingredient_id",
            sa.Integer(),
            sa.ForeignKey("ingredients.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("is_optional", sa.Boolean(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_recipe_ingredients_quantity_positive"),
    )
    op.create_table(
        "ingredient_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "ingredient_id",
            sa.Integer(),
            sa.ForeignKey("ingredients.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("estimated_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("source", sa.String(length=200), nullable=True),
        sa.Column(
            "observed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("quantity > 0", name="ck_ingredient_prices_quantity_positive"),
        sa.CheckConstraint("estimated_price >= 0", name="ck_ingredient_prices_price_nonnegative"),
    )
    op.create_index("ix_ingredient_prices_ingredient_id", "ingredient_prices", ["ingredient_id"])
    op.create_table(
        "recipe_tags",
        sa.Column(
            "recipe_id",
            sa.Integer(),
            sa.ForeignKey("recipes.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("name", sa.String(length=64), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("recipe_tags")
    op.drop_index("ix_ingredient_prices_ingredient_id", table_name="ingredient_prices")
    op.drop_table("ingredient_prices")
    op.drop_table("recipe_ingredients")
    op.drop_index("ix_ingredients_normalized_name", table_name="ingredients")
    op.drop_table("ingredients")
    op.drop_table("recipes")
