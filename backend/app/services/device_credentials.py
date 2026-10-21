"""Opted-in device login, independent of the session ended by logout.

Android gates the random secret with fingerprint-only Keystore decryption. The
API authenticates that secret, not biometric data or a client-supplied success.
"""

import secrets
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.accounts import Customer
from app.models.auth_security import DeviceCredential
from app.services import auth
from app.services.account_security import database_now, utc


def require_enabled(settings: Settings):
    if not settings.auth_security_enabled:
        raise HTTPException(503, "Fingerprint login is not available from this service yet")


def _account_lock(session: Session, customer_id: int):
    return session.scalar(select(Customer).where(Customer.id == customer_id).with_for_update())


def enroll(session: Session, customer: Customer, access: str, settings: Settings, existing_id=None):
    require_enabled(settings)
    _account_lock(session, customer.id)
    # Recovery/logout may have revoked the access token while this request waited.
    auth.current_customer(session, access)
    now = database_now(session)
    session.execute(
        delete(DeviceCredential).where(
            DeviceCredential.customer_id == customer.id,
            DeviceCredential.expires_at <= now,
        )
    )
    if existing_id:
        session.execute(
            delete(DeviceCredential).where(
                DeviceCredential.id == existing_id,
                DeviceCredential.customer_id == customer.id,
            )
        )
    existing = session.scalars(
        select(DeviceCredential)
        .where(DeviceCredential.customer_id == customer.id)
        .order_by(DeviceCredential.absolute_expires_at.desc(), DeviceCredential.id)
    ).all()
    for old in existing[4:]:
        session.delete(old)
    token = secrets.token_urlsafe(32)
    row = DeviceCredential(
        id=str(uuid4()),
        customer_id=customer.id,
        token_hash=auth.token_hash(token),
        expires_at=now
        + timedelta(days=min(settings.refresh_token_days, settings.session_absolute_days)),
        absolute_expires_at=now + timedelta(days=settings.session_absolute_days),
    )
    session.add(row)
    session.commit()
    return {"credential_id": row.id, "device_token": token}


def login(session: Session, token: str, settings: Settings):
    require_enabled(settings)
    hashed = auth.token_hash(token)
    customer_id = session.scalar(
        select(DeviceCredential.customer_id).where(DeviceCredential.token_hash == hashed)
    )
    if customer_id is None:
        raise auth.unauthorized()
    customer = _account_lock(session, customer_id)
    row = session.scalar(select(DeviceCredential).where(DeviceCredential.token_hash == hashed))
    now = database_now(session)
    if (
        row is None
        or customer is None
        or min(utc(row.expires_at), utc(row.absolute_expires_at)) <= now
    ):
        raise auth.unauthorized()
    row.expires_at = min(
        now + timedelta(days=settings.refresh_token_days), utc(row.absolute_expires_at)
    )
    # _new_session commits both the idle renewal and ordinary session atomically
    # under the same account lock used by password recovery/change.
    return auth._new_session(session, customer, settings)


def remove(
    session: Session, customer: Customer, access: str, credential_id: str, settings: Settings
):
    require_enabled(settings)
    _account_lock(session, customer.id)
    auth.current_customer(session, access)
    session.execute(
        delete(DeviceCredential).where(
            DeviceCredential.id == credential_id,
            DeviceCredential.customer_id == customer.id,
        )
    )
    session.commit()
