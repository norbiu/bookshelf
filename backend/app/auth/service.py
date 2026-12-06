"""Household user, sessions and database-backed login throttling."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from ipaddress import ip_address
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.auth.models import HouseholdUser, LoginAttempt, UserSession
from app.core.config import Settings
from app.core.security import (
    derive_csrf_token,
    hash_password,
    new_token,
    password_needs_rehash,
    sha256_hex,
    verify_password,
)

LAST_SEEN_RESOLUTION = timedelta(minutes=5)


# --- Client IP -------------------------------------------------------------------------------


def resolve_client_ip(peer: str | None, forwarded_for: str | None, settings: Settings) -> str:
    """Use X-Forwarded-For only when the direct peer is a trusted proxy (technical spec §9)."""
    networks = settings.trusted_proxy_networks

    def trusted(value: str) -> bool:
        try:
            addr = ip_address(value)
        except ValueError:
            return False
        return any(addr in net for net in networks)

    client = peer or "unknown"
    if not forwarded_for or not trusted(client):
        return client
    hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
    # Walk from the nearest hop outwards; the first untrusted address is the client.
    for hop in reversed(hops):
        if not trusted(hop):
            return hop
        client = hop
    return client


# --- Throttling ------------------------------------------------------------------------------


@dataclass(frozen=True)
class ThrottleDecision:
    retry_after_seconds: int | None
    delay_seconds: float


def _counted_failures(
    db: Session, column: InstrumentedAttribute[Any], key: str, now: datetime, settings: Settings
) -> list[datetime]:
    """Failure timestamps in the rolling window after the key's most recent success, oldest first."""
    last_success = (
        select(func.max(LoginAttempt.attempted_at))
        .where(column == key, LoginAttempt.succeeded.is_(True))
        .scalar_subquery()
    )
    window_start = now - timedelta(minutes=settings.login_window_minutes)
    rows = db.scalars(
        select(LoginAttempt.attempted_at)
        .where(
            column == key,
            LoginAttempt.succeeded.is_(False),
            LoginAttempt.attempted_at > window_start,
            or_(last_success.is_(None), LoginAttempt.attempted_at > last_success),
        )
        .order_by(LoginAttempt.attempted_at)
    )
    return list(rows)


def username_delay(failures: int, settings: Settings) -> float:
    if failures < settings.login_delay_free_failures:
        return 0.0
    exponent = failures - settings.login_delay_free_failures
    # Cap the exponent so huge failure counts cannot overflow.
    delay = settings.login_delay_base_seconds * (2 ** min(exponent, 64))
    return float(min(delay, settings.login_delay_max_seconds))


def evaluate_throttle(
    db: Session, client_ip: str, username: str, now: datetime, settings: Settings
) -> ThrottleDecision:
    ip_failures = _counted_failures(db, LoginAttempt.client_ip, client_ip, now, settings)
    limit = settings.login_max_failures_per_ip
    if len(ip_failures) >= limit:
        # The limit stops applying once enough failures have left the window to drop below it.
        releasing = ip_failures[len(ip_failures) - limit]
        free_at = releasing + timedelta(minutes=settings.login_window_minutes)
        retry_after = max(1, math.ceil((free_at - now).total_seconds()))
        return ThrottleDecision(retry_after_seconds=retry_after, delay_seconds=0)
    user_failures = _counted_failures(db, LoginAttempt.username, username, now, settings)
    return ThrottleDecision(None, username_delay(len(user_failures), settings))


# --- Sessions --------------------------------------------------------------------------------


@dataclass(frozen=True)
class LoginResult:
    user: HouseholdUser
    session_token: str
    csrf_token: str


def authenticate(
    db: Session,
    *,
    username: str,
    password: str,
    client_ip: str,
    previous_token: str | None,
    now: datetime,
    settings: Settings,
) -> LoginResult | None:
    """Verify the password, record the attempt and, on success, create a new session."""
    user = db.scalar(select(HouseholdUser).where(HouseholdUser.username == username))
    ok = verify_password(user.password_hash if user else None, password)
    db.add(LoginAttempt(client_ip=client_ip, username=username, succeeded=ok, attempted_at=now))
    if not ok or user is None:
        db.commit()
        return None

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    if previous_token:
        db.execute(
            update(UserSession)
            .where(
                UserSession.token_hash == sha256_hex(previous_token),
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
    token = new_token()
    csrf = derive_csrf_token(token)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=sha256_hex(token),
            csrf_token_hash=sha256_hex(csrf),
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(days=settings.session_ttl_days),
        )
    )
    cleanup(db, now, settings)
    db.commit()
    return LoginResult(user=user, session_token=token, csrf_token=csrf)


def find_valid_session(db: Session, token: str, now: datetime) -> UserSession | None:
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == sha256_hex(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )
    if session is not None and now - session.last_seen_at >= LAST_SEEN_RESOLUTION:
        session.last_seen_at = now  # informational only; never extends expiry
        db.commit()
    return session


def revoke_session(db: Session, session: UserSession, now: datetime) -> None:
    session.revoked_at = now
    db.commit()


def cleanup(db: Session, now: datetime, settings: Settings) -> None:
    """Remove expired or revoked sessions and attempts older than the throttling window."""
    db.execute(
        delete(UserSession).where(
            or_(UserSession.expires_at <= now, UserSession.revoked_at.is_not(None))
        )
    )
    db.execute(
        delete(LoginAttempt).where(
            LoginAttempt.attempted_at <= now - timedelta(minutes=settings.login_window_minutes)
        )
    )


# --- Household user (CLI) --------------------------------------------------------------------


class OtherUserExistsError(Exception):
    def __init__(self, username: str) -> None:
        super().__init__(username)
        self.username = username


def create_or_reset_user(db: Session, username: str, password: str, now: datetime) -> bool:
    """Create the household user, or reset its password. Returns True when created.

    Resetting a password revokes all of the user's sessions.
    """
    user = db.scalar(select(HouseholdUser).where(HouseholdUser.username == username))
    if user is None:
        other = db.scalar(select(HouseholdUser.username).limit(1))
        if other is not None:
            raise OtherUserExistsError(other)
        db.add(HouseholdUser(username=username, password_hash=hash_password(password)))
        db.commit()
        return True
    user.password_hash = hash_password(password)
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return False
