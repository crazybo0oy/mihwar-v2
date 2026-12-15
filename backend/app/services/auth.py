"""Login, logout, password change, with throttling and auditing."""
from datetime import timedelta

from fastapi import Request
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.config import get_settings
from app.core.errors import AppError, TooManyRequests, Unauthorized
from app.models.base import utcnow
from app.models.identity import LoginAttempt, User, UserSession
from app.security.passwords import hash_password, needs_rehash, password_policy_errors, verify_password
from app.security.sessions import client_ip, create_session, revoke_user_sessions
from app.services import audit

INVALID_CREDENTIALS = "اسم المستخدم أو كلمة المرور غير صحيحة."


def _locked_message(minutes: int) -> str:
    return f"تم إيقاف الدخول مؤقتا بسبب تكرار المحاولات الفاشلة. يرجى المحاولة بعد {minutes} دقيقة."


def _set_login_state(db: Session, user: User, **values) -> None:
    """Write login bookkeeping without bumping the optimistic-lock version.

    A user signing in must not make an administrator's open edit form stale.
    """
    db.execute(update(User).where(User.id == user.id).values(**values).execution_options(synchronize_session=False))
    for k, v in values.items():
        set_committed_value(user, k, v)


def login(db: Session, request: Request, username: str, password: str) -> tuple[User, UserSession, str]:
    s = get_settings()
    uname = (username or "").strip().lower()[:60]
    ip = client_ip(request)
    now = utcnow()
    window_start = now - timedelta(minutes=s.login_lockout_minutes)

    # IP-wide throttle (protects against password spraying across accounts).
    ip_failures = db.scalar(
        select(func.count()).select_from(LoginAttempt).where(
            LoginAttempt.ip_address == ip, LoginAttempt.succeeded.is_(False), LoginAttempt.attempted_at >= window_start
        )
    ) or 0
    if ip and ip_failures >= s.login_ip_max_failures:
        audit.record(db, "login_blocked", username=uname, ip=ip, succeeded=False, note="ip_throttle")
        db.commit()
        raise TooManyRequests(_locked_message(s.login_lockout_minutes))

    user = db.scalar(select(User).where(User.username == uname))

    if user is not None and user.locked_until and user.locked_until > now:
        remaining = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        db.add(LoginAttempt(username=uname, ip_address=ip, succeeded=False))
        audit.record(db, "login_blocked", user=user, ip=ip, succeeded=False, note="account_locked")
        db.commit()
        raise TooManyRequests(_locked_message(remaining))

    if user is None:
        # Same throttling behaviour for unknown usernames (no account enumeration).
        failures = db.scalar(
            select(func.count()).select_from(LoginAttempt).where(
                LoginAttempt.username == uname, LoginAttempt.succeeded.is_(False), LoginAttempt.attempted_at >= window_start
            )
        ) or 0
        verify_password(None, password)  # equalize timing
        db.add(LoginAttempt(username=uname, ip_address=ip, succeeded=False))
        audit.record(db, "login_failed", username=uname, ip=ip, succeeded=False, note="unknown_user")
        db.commit()
        if failures + 1 > s.login_max_failures:
            raise TooManyRequests(_locked_message(s.login_lockout_minutes))
        raise Unauthorized(INVALID_CREDENTIALS, code="invalid_credentials")

    ok = verify_password(user.password_hash, password)
    usable = user.is_active and user.archived_at is None
    if not ok or not usable:
        db.add(LoginAttempt(username=uname, ip_address=ip, succeeded=False))
        note = "bad_password" if not ok else "inactive_user"
        if not ok:
            count = (user.failed_login_count or 0) + 1
            locked_until = user.locked_until
            if count >= s.login_max_failures:
                locked_until, count, note = now + timedelta(minutes=s.login_lockout_minutes), 0, "bad_password_locked"
            _set_login_state(db, user, failed_login_count=count, locked_until=locked_until)
        audit.record(db, "login_failed", user=user, ip=ip, succeeded=False, note=note)
        db.commit()
        if user.locked_until and user.locked_until > now:
            raise TooManyRequests(_locked_message(s.login_lockout_minutes))
        raise Unauthorized(INVALID_CREDENTIALS, code="invalid_credentials")

    values = {"failed_login_count": 0, "locked_until": None, "last_login_at": now}
    if needs_rehash(user.password_hash):
        values["password_hash"] = hash_password(password)
    _set_login_state(db, user, **values)
    db.add(LoginAttempt(username=uname, ip_address=ip, succeeded=True))
    sess, token = create_session(db, user.id, request)
    audit.record(db, "login", user=user, ip=ip, entity_type="user", entity_id=user.id, entity_label=user.full_name)
    db.commit()
    return user, sess, token


def logout(db: Session, request: Request, user: User, sess: UserSession) -> None:
    sess.revoked_at = utcnow()
    sess.revoke_reason = "logout"
    audit.record(db, "logout", user=user, ip=client_ip(request))
    db.commit()


def change_password(db: Session, request: Request, user: User, sess: UserSession, current: str, new: str) -> None:
    if not verify_password(user.password_hash, current):
        audit.record(db, "password_change", user=user, ip=client_ip(request), succeeded=False, note="wrong_current")
        db.commit()
        raise AppError("كلمة المرور الحالية غير صحيحة.", code="wrong_password")
    errors = password_policy_errors(new, user.username)
    if verify_password(user.password_hash, new):
        errors.append("يجب أن تختلف كلمة المرور الجديدة عن الحالية.")
    if errors:
        raise AppError(" ".join(errors), code="weak_password", status_code=422)
    user.password_hash = hash_password(new)
    user.password_changed_at = utcnow()
    user.must_change_password = False
    user.updated_by = user.id
    revoke_user_sessions(db, user.id, "password_change", except_id=sess.id)
    audit.record(db, "password_change", user=user, ip=client_ip(request), entity_type="user", entity_id=user.id)
    db.commit()
