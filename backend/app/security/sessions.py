"""Server-side session tokens and cookies."""
import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.base import utcnow
from app.models.identity import UserSession


def hash_token(token: str) -> str:
    key = get_settings().secret_key.encode()
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def client_ip(request: Request) -> str | None:
    # Nginx sets X-Real-IP; the backend port is never exposed directly.
    ip = request.headers.get("x-real-ip") or (request.client.host if request.client else None)
    return ip[:45] if ip else None


def create_session(db: Session, user_id, request: Request) -> tuple[UserSession, str]:
    s = get_settings()
    token = secrets.token_urlsafe(32)
    now = utcnow()
    sess = UserSession(
        user_id=user_id,
        token_hash=hash_token(token),
        csrf_token=secrets.token_urlsafe(32),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=s.session_max_hours),
        ip_address=client_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:300],
    )
    db.add(sess)
    return sess, token


def find_session(db: Session, token: str) -> UserSession | None:
    return db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))


def session_state(sess: UserSession) -> str | None:
    """Return None if valid, otherwise the reason it is not."""
    s = get_settings()
    now = utcnow()
    if sess.revoked_at is not None:
        return "revoked"
    if sess.expires_at <= now:
        return "expired"
    if sess.last_seen_at + timedelta(minutes=s.session_idle_minutes) <= now:
        return "idle"
    return None


def revoke_user_sessions(db: Session, user_id, reason: str, except_id=None) -> int:
    q = select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    count = 0
    now = utcnow()
    for sess in db.scalars(q):
        if except_id is not None and sess.id == except_id:
            continue
        sess.revoked_at = now
        sess.revoke_reason = reason
        count += 1
    return count


def set_session_cookies(response: Response, token: str, csrf_token: str) -> None:
    s = get_settings()
    max_age = s.session_max_hours * 3600
    response.set_cookie(
        s.session_cookie_name, token, max_age=max_age, httponly=True,
        secure=s.cookie_secure, samesite="strict", path="/",
    )
    # Readable by JS so it can be echoed in the X-CSRF-Token header (double submit + server binding).
    response.set_cookie(
        s.csrf_cookie_name, csrf_token, max_age=max_age, httponly=False,
        secure=s.cookie_secure, samesite="strict", path="/",
    )


def clear_session_cookies(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(s.session_cookie_name, path="/")
    response.delete_cookie(s.csrf_cookie_name, path="/")
