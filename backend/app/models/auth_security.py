"""Opt-in security tables. Existing account/session columns remain deploy compatible."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class EmailGate(Base):
    """One small row serializes quota admission across processes, never delivery."""

    __tablename__ = "auth_email_gate"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)


class EmailChallenge(Base):
    __tablename__ = "auth_email_challenges"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    purpose: Mapped[str] = mapped_column(String(16))
    email: Mapped[str] = mapped_column(String(254), index=True)
    address_hash: Mapped[str] = mapped_column(String(64), index=True)
    ip_hash: Mapped[str] = mapped_column(String(64), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    name: Mapped[str | None] = mapped_column(String(80))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    delivery: Mapped[str] = mapped_column(String(16), default="reserved")


class AuthAbuse(Base):
    __tablename__ = "auth_abuse"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    excess: Mapped[int] = mapped_column(Integer, default=0)
    blocked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class VerifiedEmail(Base):
    __tablename__ = "auth_verified_emails"
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True
    )
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SessionLifetime(Base):
    __tablename__ = "auth_session_lifetimes"
    session_id: Mapped[str] = mapped_column(
        ForeignKey("customer_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SpentRefresh(Base):
    __tablename__ = "auth_spent_refresh"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("customer_sessions.id", ondelete="CASCADE"), index=True
    )


class DeviceCredential(Base):
    """Separate, hashed device login secret; never an access/refresh token."""

    __tablename__ = "auth_device_credentials"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
