import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.auth import AuthSession
from app.models.merchant import User

SESSION_COOKIE = "finsight_session"
CSRF_COOKIE = "finsight_csrf"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_session(
    db: Session,
    user: User,
    *,
    now: datetime | None = None,
) -> tuple[AuthSession, str, str]:
    timestamp = now or utcnow()
    session_token = new_opaque_token()
    csrf_token = new_opaque_token()
    session = AuthSession(
        merchant_id=user.merchant_id,
        user_id=user.id,
        session_token_hash=hash_token(session_token),
        csrf_token_hash=hash_token(csrf_token),
        last_seen_at=timestamp,
        expires_at=timestamp + timedelta(minutes=settings.auth_session_ttl_minutes),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, session_token, csrf_token


def resolve_session(
    db: Session,
    session_token: str | None,
    *,
    now: datetime | None = None,
) -> AuthSession | None:
    if not session_token:
        return None
    timestamp = now or utcnow()
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.session_token_hash == hash_token(session_token),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > timestamp,
        )
    )
    if session is None:
        return None
    last_seen = session.last_seen_at
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    if timestamp - last_seen > timedelta(minutes=settings.auth_idle_timeout_minutes):
        return None
    return session


def touch_session(db: Session, session: AuthSession, *, now: datetime | None = None) -> None:
    session.last_seen_at = now or utcnow()
    db.commit()


def rotate_csrf(db: Session, session: AuthSession) -> str:
    csrf_token = new_opaque_token()
    session.csrf_token_hash = hash_token(csrf_token)
    db.commit()
    return csrf_token


def csrf_token_matches(session: AuthSession, token: str | None) -> bool:
    if not token:
        return False
    return secrets.compare_digest(hash_token(token), session.csrf_token_hash)


def revoke_session(db: Session, session: AuthSession, *, now: datetime | None = None) -> None:
    if session.revoked_at is None:
        session.revoked_at = now or utcnow()
        db.commit()


def revoke_user_sessions(db: Session, merchant_id: str, user_id: str, *, now: datetime | None = None) -> int:
    timestamp = now or utcnow()
    sessions = db.scalars(
        select(AuthSession).where(
            AuthSession.merchant_id == merchant_id,
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
    ).all()
    for session in sessions:
        session.revoked_at = timestamp
    if sessions:
        db.commit()
    return len(sessions)


def list_sessions(db: Session, merchant_id: str, limit: int = 100) -> list[AuthSession]:
    return list(
        db.scalars(
            select(AuthSession)
            .where(AuthSession.merchant_id == merchant_id)
            .order_by(AuthSession.created_at.desc())
            .limit(limit)
        ).all()
    )


def move_session(db: Session, session: AuthSession, user: User) -> str:
    session.merchant_id = user.merchant_id
    session.user_id = user.id
    csrf_token = new_opaque_token()
    session.csrf_token_hash = hash_token(csrf_token)
    db.commit()
    return csrf_token
