"""Persistent ownership proofs and conservative, serialized email admission.

Every accepted request sends the same neutral message, including unknown recovery
addresses and duplicate registrations. No account lookup occurs before delivery.
"""

import hashlib
import hmac
import ipaddress
import json
import math
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.accounts import Customer, CustomerSession
from app.models.auth_security import AuthAbuse, EmailChallenge, EmailGate, VerifiedEmail
from app.schemas.auth_security import ChallengeResponse
from app.services import auth, auth_email


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def database_now(session: Session) -> datetime:
    clock = func.clock_timestamp() if session.bind.dialect.name == "postgresql" else func.now()
    return utc(session.scalar(select(clock)))


def digest(settings: Settings, value: str) -> str:
    return hmac.new(
        settings.auth_code_secret.get_secret_value().encode(), value.encode(), hashlib.sha256
    ).hexdigest()


def enabled(settings: Settings) -> None:
    if not settings.auth_security_enabled:
        raise HTTPException(503, "Account email features are not enabled yet")
    if len(settings.auth_code_secret.get_secret_value()) < 32:
        raise HTTPException(503, "Account email features are temporarily unavailable")


def gate(session: Session) -> datetime:
    # PostgreSQL INSERT ON CONFLICT waits for a concurrent first insertion. Keep
    # the singleton even when pruning old events. SQLite is for serial unit tests.
    if session.bind.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    session.execute(insert(EmailGate).values(id=1).on_conflict_do_nothing())
    session.scalar(select(EmailGate).where(EmailGate.id == 1).with_for_update())
    return database_now(session)


def abuse_row(session: Session, key: str, now: datetime) -> AuthAbuse:
    row = session.get(AuthAbuse, key)
    if row is None:
        row = AuthAbuse(key=key, failures=0, excess=0, updated_at=now)
        session.add(row)
    elif utc(row.updated_at) <= now - timedelta(hours=1):
        row.failures = row.excess = 0
    return row


def limited(seconds: float) -> HTTPException:
    return HTTPException(
        429,
        "Too many attempts. Please wait before trying again.",
        headers={"Retry-After": str(max(1, math.ceil(seconds)))},
    )


def _response(row: EmailChallenge, now: datetime, settings: Settings) -> ChallengeResponse:
    return ChallengeResponse(
        challenge_id=row.id,
        expires_in=max(0, int((utc(row.expires_at) - now).total_seconds())),
        resend_after=max(
            0,
            math.ceil(
                (
                    utc(row.created_at)
                    + timedelta(seconds=settings.auth_email_interval_seconds)
                    - now
                ).total_seconds()
            ),
        ),
    )


def start(
    session: Session,
    settings: Settings,
    *,
    purpose: str,
    email: str,
    request_id: str,
    ip: str,
    name: str | None = None,
    password: str | None = None,
) -> ChallengeResponse:
    enabled(settings)
    if not settings.email_delivery_enabled or not settings.resend_api_key.get_secret_value():
        raise HTTPException(503, "Email delivery is temporarily unavailable. Please retry later.")
    # Do not retain any fast verifier for a low-entropy password, even an HMAC.
    # Pending registration retries compare the existing Argon2 hash instead.
    payload_hash = digest(settings, json.dumps([purpose, email, name]))
    address_hash = digest(settings, "address:" + email)
    try:
        address = ipaddress.ip_address(ip)
        if address.version == 6:
            ip = str(ipaddress.ip_network(f"{address}/64", strict=False))
    except ValueError:
        ip = "unknown"
    ip_hash = digest(settings, "ip:" + ip)
    now = gate(session)
    old = session.scalar(select(EmailChallenge).where(EmailChallenge.request_id == request_id))
    if old:
        changed_password = (
            password is not None
            and old.password_hash is not None
            and not auth.passwords.verify(password, old.password_hash)
        )
        if not hmac.compare_digest(old.payload_hash, payload_hash) or changed_password:
            session.rollback()
            raise HTTPException(409, "Request identifier was already used. Start a new request.")
        result = _response(old, now, settings)
        session.rollback()
        return result  # Never retry a potentially already delivered message.

    bucket = abuse_row(session, address_hash, now)
    if bucket.blocked_until and utc(bucket.blocked_until) > now:
        wait = (utc(bucket.blocked_until) - now).total_seconds()
        session.rollback()
        raise limited(wait)
    # Exact rolling windows; the UTC daily global budget also matches Resend's day.
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    hour = now - timedelta(hours=1)
    day = now - timedelta(days=1)
    rows = session.execute(
        select(
            EmailChallenge.created_at, EmailChallenge.address_hash, EmailChallenge.ip_hash
        ).where(EmailChallenge.created_at > min(day, day_start))
    ).all()
    address_times = sorted(utc(t) for t, a, _ in rows if a == address_hash)
    ip_times = sorted(utc(t) for t, _, i in rows if i == ip_hash)
    global_times = sorted(utc(t) for t, _, _ in rows if utc(t) >= day_start)
    waits = [0.0]
    if address_times:
        waits.append(
            settings.auth_email_interval_seconds - (now - address_times[-1]).total_seconds()
        )
    for times, boundary, ceiling, window in [
        (address_times, hour, settings.auth_email_address_hourly, timedelta(hours=1)),
        (address_times, day, settings.auth_email_address_daily, timedelta(days=1)),
        (ip_times, hour, settings.auth_email_ip_hourly, timedelta(hours=1)),
        (ip_times, day, settings.auth_email_ip_daily, timedelta(days=1)),
        (global_times, day_start, settings.auth_email_daily_budget, timedelta(days=1)),
    ]:
        active = [t for t in times if t > boundary or boundary == day_start and t == boundary]
        if len(active) >= ceiling:
            until = day_start + window if times is global_times else active[-ceiling] + window
            waits.append((until - now).total_seconds())
    if max(waits) > 0:
        bucket.excess += 1
        bucket.updated_at = now
        if bucket.excess >= 5:
            bucket.blocked_until = now + timedelta(hours=1)
            waits.append(3600)
        session.commit()
        raise limited(max(waits))

    # Bound short-lived PII and accumulated token challenges; counts retain 48h.
    session.execute(
        delete(EmailChallenge).where(EmailChallenge.created_at < now - timedelta(days=2))
    )
    session.execute(
        delete(AuthAbuse)
        .where(AuthAbuse.updated_at < now - timedelta(days=2))
        .execution_options(synchronize_session="fetch")
    )
    session.execute(
        update(EmailChallenge)
        .where(EmailChallenge.email == email, EmailChallenge.purpose == purpose)
        .values(consumed=True, password_hash=None)
    )
    code = f"{secrets.randbelow(100_000_000):08d}"
    challenge_id = str(uuid4())
    row = EmailChallenge(
        id=challenge_id,
        request_id=request_id,
        payload_hash=payload_hash,
        purpose=purpose,
        email=email,
        address_hash=address_hash,
        ip_hash=ip_hash,
        code_hash=digest(settings, f"{purpose}:{challenge_id}:{code}"),
        name=name,
        password_hash=auth.passwords.hash(password) if password is not None else None,
        created_at=now,
        expires_at=now + timedelta(minutes=settings.auth_code_minutes),
    )
    session.add(row)
    bucket.updated_at = now
    session.commit()  # No database locks held during an external network call.
    delivered = auth_email.send_code(settings, email, code, challenge_id)
    session.execute(
        update(EmailChallenge)
        .where(EmailChallenge.id == challenge_id)
        .values(delivery="accepted" if delivered else "failed")
    )
    session.commit()
    # Provider failures still consume the reservation; the client must explicitly
    # start a new request after the cooldown, not automatically resend.
    return _response(row, now, settings)


def consume(session: Session, settings: Settings, challenge_id: str, code: str, purpose: str):
    enabled(settings)
    now = gate(session)
    row = session.get(EmailChallenge, challenge_id)
    invalid = HTTPException(400, "Code is invalid, expired or already used. Request a new code.")
    if row is None or row.purpose != purpose:
        session.rollback()
        raise invalid
    bucket = abuse_row(session, row.address_hash, now)
    if bucket.blocked_until and utc(bucket.blocked_until) > now:
        wait = (utc(bucket.blocked_until) - now).total_seconds()
        session.rollback()
        raise limited(wait)
    if row.consumed or utc(row.expires_at) <= now or row.attempts >= settings.auth_code_attempts:
        session.rollback()
        raise invalid
    if not hmac.compare_digest(row.code_hash, digest(settings, f"{purpose}:{row.id}:{code}")):
        row.attempts += 1
        bucket.failures += 1
        bucket.updated_at = now
        if (
            row.attempts >= settings.auth_code_attempts
            or bucket.failures >= settings.auth_code_attempts
        ):
            row.consumed = True
            row.password_hash = None
            bucket.blocked_until = now + timedelta(hours=1)
            session.commit()
            raise limited(3600)
        session.commit()
        raise invalid
    row.consumed = True
    bucket.failures = bucket.excess = 0
    return row, now  # Caller commits proof and account mutation atomically.


def mark_verified(session: Session, customer_id: int, now: datetime) -> None:
    row = session.get(VerifiedEmail, customer_id)
    if row is None:
        session.add(VerifiedEmail(customer_id=customer_id, verified_at=now))
    else:
        row.verified_at = now


def invalidate_codes(session: Session, email: str) -> None:
    session.execute(
        update(EmailChallenge)
        .where(EmailChallenge.email == email)
        .values(consumed=True, password_hash=None)
    )


def finish_registration(session: Session, settings: Settings, challenge_id: str, code: str):
    row, now = consume(session, settings, challenge_id, code, "registration")
    # The global proof gate also serializes duplicate registrations.
    existing = session.scalar(select(Customer).where(Customer.email == row.email))
    if existing:
        row.password_hash = None
        session.commit()
        raise HTTPException(
            400, "Could not create the account. Try signing in or resetting your password."
        )
    customer = Customer(name=row.name, email=row.email, password_hash=row.password_hash)
    row.password_hash = None
    session.add(customer)
    session.flush()
    mark_verified(session, customer.id, now)
    return auth._new_session(session, customer, settings)


def finish_recovery(
    session: Session, settings: Settings, challenge_id: str, code: str, password: str
):
    # Hash before proof transaction so invalid/unknown and known requests do equal work.
    password_hash = auth.passwords.hash(password)
    row, now = consume(session, settings, challenge_id, code, "recovery")
    customer = session.scalar(select(Customer).where(Customer.email == row.email).with_for_update())
    if customer:
        customer.password_hash = password_hash
        session.execute(delete(CustomerSession).where(CustomerSession.customer_id == customer.id))
        from app.models.auth_security import DeviceCredential

        session.execute(delete(DeviceCredential).where(DeviceCredential.customer_id == customer.id))
        mark_verified(session, customer.id, now)
        invalidate_codes(session, customer.email)
    session.commit()  # Same success response for unknown addresses.


def finish_verification(
    session: Session, settings: Settings, customer: Customer, challenge_id: str, code: str
):
    row, now = consume(session, settings, challenge_id, code, "verification")
    if row.email != customer.email:
        session.rollback()
        raise HTTPException(400, "Code does not match this account")
    mark_verified(session, customer.id, now)
    session.commit()
