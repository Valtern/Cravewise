"""Add opt-in ownership proofs, admission controls and session lifetimes.

Revision ID: 0008_account_security
Revises: 0007_nullable_budget
No existing accounts, sessions or catalog rows are modified.
"""

import sqlalchemy as sa

from alembic import op

revision = "0008_account_security"
down_revision = "0007_nullable_budget"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("auth_email_gate", sa.Column("id", sa.Integer(), primary_key=True))
    op.execute("INSERT INTO auth_email_gate (id) VALUES (1)")
    op.create_table(
        "auth_email_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("request_id", sa.String(36), nullable=False, unique=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("address_hash", sa.String(64), nullable=False),
        sa.Column("ip_hash", sa.String(64), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("name", sa.String(80)),
        sa.Column("password_hash", sa.String(255)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed", sa.Boolean(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("delivery", sa.String(16), nullable=False),
    )
    for column in ("email", "address_hash", "ip_hash", "created_at"):
        op.create_index(f"ix_auth_email_challenges_{column}", "auth_email_challenges", [column])
    op.create_table(
        "auth_abuse",
        sa.Column("key", sa.String(80), primary_key=True),
        sa.Column("failures", sa.Integer(), nullable=False),
        sa.Column("excess", sa.Integer(), nullable=False),
        sa.Column("blocked_until", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_abuse_updated_at", "auth_abuse", ["updated_at"])
    op.create_table(
        "auth_verified_emails",
        sa.Column(
            "customer_id",
            sa.Integer(),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "auth_session_lifetimes",
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("customer_sessions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "auth_spent_refresh",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("customer_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_index("ix_auth_spent_refresh_session_id", "auth_spent_refresh", ["session_id"])
    op.create_table(
        "auth_device_credentials",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "customer_id",
            sa.Integer(),
            sa.ForeignKey("customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_auth_device_credentials_customer_id", "auth_device_credentials", ["customer_id"]
    )


def downgrade():
    # Explicit owner operation only; disable flags and drain requests first.
    for table in (
        "auth_device_credentials",
        "auth_spent_refresh",
        "auth_session_lifetimes",
        "auth_verified_emails",
        "auth_abuse",
        "auth_email_challenges",
        "auth_email_gate",
    ):
        op.drop_table(table)
