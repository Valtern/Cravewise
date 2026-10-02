"""Account-bound pantry and meal preferences.

Revision ID: 0003_customer_preferences
Revises: 0002_customer_auth
"""

import sqlalchemy as sa

from alembic import op

revision = "0003_customer_preferences"
down_revision = "0002_customer_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customer_preferences",
        sa.Column(
            "customer_id",
            sa.Integer(),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("pantry", sa.JSON(), nullable=False),
        sa.Column("budget", sa.Integer(), nullable=False),
        sa.Column("restrictions", sa.JSON(), nullable=False),
        sa.CheckConstraint("budget >= 0 AND budget <= 1000", name="ck_preferences_budget"),
    )


def downgrade() -> None:
    op.drop_table("customer_preferences")
