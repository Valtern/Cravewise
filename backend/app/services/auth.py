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

from app.core.settings import Settings
from app.models.accounts import Customer, CustomerSession
from app.models.auth_security import AuthAbuse, DeviceCredential, SessionLifetime, SpentRefresh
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
        expires_at=datetime.now(UTC)
        + timedelta(
            days=(
                min(settings.refresh_token_days, settings.session_absolute_days)
                if settings.auth_security_enabled
                else settings.refresh_token_days
            )
        ),
    )
    result = _tokens(row, customer, settings)
    session.add(row)
    if settings.auth_security_enabled:
        session.flush()
        session.add(
            SessionLifetime(
                session_id=row.id,
                absolute_expires_at=datetime.now(UTC)
                + timedelta(days=settings.session_absolute_days),
            )
        )
    session.commit()
    return result


def register(session: Session, data: RegisterRequest, settings: Settings) -> SessionResponse:
    if settings.registration_verification_required:
        # Fail closed even if an operator misconfigures the email feature flags.
        raise HTTPException(403, detail="Verify your email using an updated CraveWise app")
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
    bucket = None
    if settings.auth_security_enabled:
        from app.services.account_security import database_now, limited, utc

        if session.bind.dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert
        now = database_now(session)
        key = "login:" + token_hash(email)
        session.execute(
            insert(AuthAbuse)
            .values(
                key=key,
                failures=0,
                excess=0,
                updated_at=now,
            )
            .on_conflict_do_nothing()
        )
        bucket = session.scalar(select(AuthAbuse).where(AuthAbuse.key == key).with_for_update())
        if bucket.blocked_until and utc(bucket.blocked_until) > now:
            wait = (utc(bucket.blocked_until) - now).total_seconds()
            session.rollback()
            raise limited(wait)
        if utc(bucket.updated_at) <= now - timedelta(seconds=settings.login_account_window_seconds):
            bucket.failures = 0
        bucket.updated_at = now
    # Verify while holding the account lock: a password reset cannot race a login
    # using the previous password into creating a new authorized session.
    customer = session.scalar(select(Customer).where(Customer.email == email).with_for_update())
    valid, updated_hash = passwords.verify_and_update(
        password, customer.password_hash if customer else _dummy_hash
    )
    if not valid or customer is None:
        if bucket is not None:
            bucket.failures += 1
            if bucket.failures >= settings.login_account_rate_limit:
                bucket.blocked_until = now + timedelta(
                    seconds=settings.login_account_window_seconds
                )
            session.commit()
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    if bucket is not None:
        bucket.failures = 0
    if updated_hash:
        customer.password_hash = updated_hash
    return _new_session(session, customer, settings)


def refresh(session: Session, token: str, settings: Settings) -> SessionResponse:
    hashed = token_hash(token)
    if settings.auth_security_enabled:
        from app.services.account_security import database_now, utc

        # Always lock customer before session (same order as login/reset/logout).
        customer_id = session.scalar(
            select(CustomerSession.customer_id).where(
                CustomerSession.refresh_token_hash == hashed,
            )
        )
        if customer_id is None:
            customer_id = session.scalar(
                select(CustomerSession.customer_id)
                .join(
                    SpentRefresh,
                    SpentRefresh.session_id == CustomerSession.id,
                )
                .where(SpentRefresh.token_hash == hashed)
            )
        if customer_id is None:
            raise unauthorized()
        customer = session.scalar(
            select(Customer).where(Customer.id == customer_id).with_for_update()
        )
        # After waiting for a concurrent refresh, re-read hashes, not stale ORM state.
        spent = session.get(SpentRefresh, hashed)
        if spent is not None:
            session.execute(delete(CustomerSession).where(CustomerSession.id == spent.session_id))
            session.commit()
            raise unauthorized()
        row = session.scalar(
            select(CustomerSession).where(CustomerSession.refresh_token_hash == hashed)
        )
        now = database_now(session)
        if row is None or customer is None or utc(row.expires_at) <= now:
            raise unauthorized()
        lifetime = session.get(SessionLifetime, row.id)
        if lifetime is None:
            # Legacy sessions retain their current idle deadline until first use.
            lifetime = SessionLifetime(
                session_id=row.id,
                absolute_expires_at=now + timedelta(days=settings.session_absolute_days),
            )
            session.add(lifetime)
        if utc(lifetime.absolute_expires_at) <= now:
            session.delete(row)
            session.commit()
            raise unauthorized()
        session.add(SpentRefresh(token_hash=hashed, session_id=row.id))
        row.expires_at = min(
            now + timedelta(days=settings.refresh_token_days),
            utc(lifetime.absolute_expires_at),
        )
        result = _tokens(row, customer, settings)
        session.commit()
        return result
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


def logout(session: Session, token: str, settings: Settings | None = None) -> None:
    row = session.execute(
        select(CustomerSession.id, CustomerSession.customer_id).where(
            CustomerSession.refresh_token_hash == token_hash(token),
        )
    ).first()
    if row is None and settings and settings.auth_security_enabled:
        row = session.execute(
            select(CustomerSession.id, CustomerSession.customer_id)
            .join(
                SpentRefresh,
                SpentRefresh.session_id == CustomerSession.id,
            )
            .where(SpentRefresh.token_hash == token_hash(token))
        ).first()
    if row is not None:
        session.scalar(select(Customer.id).where(Customer.id == row.customer_id).with_for_update())
        session.execute(delete(CustomerSession).where(CustomerSession.id == row.id))
    session.commit()


def change_password(
    session: Session,
    customer: Customer,
    current: str,
    password: str,
    settings: Settings,
) -> None:
    # Legacy mode cannot safely revoke device credentials in the optional schema.
    # Do not change a password and later reactivate a credential bound to it.
    if not settings.auth_security_enabled:
        raise HTTPException(503, "Password changes are temporarily unavailable")
    if settings.auth_security_enabled:
        from app.services.account_security import gate

        gate(session)
    customer = session.scalar(
        select(Customer)
        .where(Customer.id == customer.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not passwords.verify(current, customer.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    customer.password_hash = passwords.hash(password)
    session.execute(delete(CustomerSession).where(CustomerSession.customer_id == customer.id))
    if settings.auth_security_enabled:
        from app.services.account_security import invalidate_codes

        session.execute(delete(DeviceCredential).where(DeviceCredential.customer_id == customer.id))
        invalidate_codes(session, customer.email)
    session.commit()
