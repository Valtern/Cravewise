"""Argon2 credentials and database-backed, rotating bearer sessions."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.accounts import Customer, CustomerSession
from app.schemas.auth import CustomerResponse, RegisterRequest, SessionResponse

passwords = PasswordHash.recommended()
# Perform the same expensive verification even when an email is absent.
_dummy_hash = passwords.hash(secrets.token_urlsafe(32))


def token_hash(token: str) -> str:
    # SHA256 is for high-entropy random tokens, never for customer passwords.
    return hashlib.sha256(token.encode()).hexdigest()


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Session is invalid or expired",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _tokens(row: CustomerSession, customer: Customer, settings: Settings) -> SessionResponse:
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    row.access_token_hash = token_hash(access)
    row.refresh_token_hash = token_hash(refresh)
    row.access_expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    return SessionResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_minutes * 60,
        customer=CustomerResponse.model_validate(customer),
    )


def _new_session(session: Session, customer: Customer, settings: Settings) -> SessionResponse:
    # Serialize per-account session creation; avoid global cleanup work on login.
    session.scalar(select(Customer.id).where(Customer.id == customer.id).with_for_update())
    session.execute(
        delete(CustomerSession).where(
            CustomerSession.customer_id == customer.id,
            CustomerSession.expires_at <= datetime.now(UTC),
        )
    )
    existing = session.scalars(
        select(CustomerSession)
        .where(
            CustomerSession.customer_id == customer.id,
        )
        .order_by(CustomerSession.expires_at.desc(), CustomerSession.id)
    ).all()
    for old in existing[4:]:
        session.delete(old)
    row = CustomerSession(
        id=str(uuid4()),
        customer_id=customer.id,
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
    )
    result = _tokens(row, customer, settings)
    session.add(row)
    session.commit()
    return result


def register(session: Session, data: RegisterRequest, settings: Settings) -> SessionResponse:
    customer = Customer(
        name=data.name,
        email=str(data.email),
        password_hash=passwords.hash(data.password.get_secret_value()),
    )
    session.add(customer)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists"
        ) from None
    return _new_session(session, customer, settings)


def login(session: Session, email: str, password: str, settings: Settings) -> SessionResponse:
    customer = session.scalar(select(Customer).where(Customer.email == email))
    valid, updated_hash = passwords.verify_and_update(
        password, customer.password_hash if customer else _dummy_hash
    )
    if not valid or customer is None:
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    if updated_hash:
        customer.password_hash = updated_hash
    return _new_session(session, customer, settings)


def refresh(session: Session, token: str, settings: Settings) -> SessionResponse:
    # PostgreSQL locks the row; a concurrent/replayed old token cannot rotate it again.
    row = session.scalar(
        select(CustomerSession)
        .where(
            CustomerSession.refresh_token_hash == token_hash(token),
            CustomerSession.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )
    if row is None:
        raise unauthorized()
    customer = session.get(Customer, row.customer_id)
    if customer is None:
        raise unauthorized()
    result = _tokens(row, customer, settings)
    session.commit()
    return result


def current_customer(session: Session, token: str) -> Customer:
    row = session.scalar(
        select(CustomerSession).where(
            CustomerSession.access_token_hash == token_hash(token),
            CustomerSession.access_expires_at > datetime.now(UTC),
            CustomerSession.expires_at > datetime.now(UTC),
        )
    )
    customer = session.get(Customer, row.customer_id) if row else None
    if customer is None:
        raise unauthorized()
    return customer


def logout(session: Session, token: str) -> None:
    session.execute(
        delete(CustomerSession).where(CustomerSession.refresh_token_hash == token_hash(token))
    )
    session.commit()
