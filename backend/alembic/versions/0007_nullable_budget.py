"""Persist explicit No limit without changing existing numeric preferences.

Revision ID: 0007_nullable_budget
Revises: 0006_reviewed_real_catalog
"""

import sqlalchemy as sa

from alembic import op

revision = "0007_nullable_budget"
down_revision = "0006_reviewed_real_catalog"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("customer_preferences") as batch:
        batch.alter_column("budget", existing_type=sa.Integer(), nullable=True)


def downgrade():
    if (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM customer_preferences WHERE budget IS NULL"))
        .scalar()
    ):
        raise ValueError("Resolve No limit preferences explicitly before reverting")
    with op.batch_alter_table("customer_preferences") as batch:
        batch.alter_column("budget", existing_type=sa.Integer(), nullable=False)
