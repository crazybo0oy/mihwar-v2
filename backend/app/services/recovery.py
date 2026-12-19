"""2.1.0 "نسيت كلمة المرور" (owner's request 2026-12-19): a recovery code set by the administrator in Settings.

On the login screen: username + recovery code + new password. The code is stored only as an Argon2id hash in
system_settings (never in the code base or in any response). Wrong codes are throttled: after
RECOVERY_MAX_FAILURES failures within the login lockout window, recovery is blocked for everyone (a short code can
otherwise be guessed). Every attempt is in the audit log. A successful reset ends the user's other sessions and
clears a login lock.
"""
from datetime import timedelta

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, TooManyRequests
from app.models.base import utcnow
from app.models.identity import LoginAttempt, User
from app.models.system import SystemSetting
from app.security.deps import CurrentUser
from app.security.passwords import hash_password, password_policy_errors, verify_password
from app.security.sessions import client_ip, revoke_user_sessions
from app.services import audit

KEY = "recovery_code_hash"
TAG = "recover:"  # login_attempts.username prefix for recovery attempts
RECOVERY_MAX_FAILURES = 5
MIN_LEN, MAX_LEN = 4, 64
FAILED = "اسم المستخدم أو رمز الاستعادة غير صحيح."


def is_set(db: Session) -> bool:
    row = db.get(SystemSetting, KEY)
    return bool(row and row.value)


def set_code(db: Session, code: str, cu: CurrentUser, ip: str | None) -> None:
    code = (code or "").strip()
    if not (MIN_LEN <= len(code) <= MAX_LEN):
        raise AppError(f"رمز الاستعادة يجب أن يكون من {MIN_LEN} إلى {MAX_LEN} خانة.", code="invalid_setting", status_code=422)
    row = db.get(SystemSetting, KEY)
    if row is None:
        row = SystemSetting(key=KEY, value_type="string", group_code="security",
                            label_ar="رمز استعادة كلمة المرور (مشفر)", is_public=False)
        db.add(row)
    row.value, row.updated_by = hash_password(code), cu.id
    audit.record(db, "settings_change", user=cu.user, ip=ip, entity_type="system_settings",
                 entity_label="رمز استعادة كلمة المرور", note="تم ضبط رمز الاستعادة")
    db.commit()


def clear_code(db: Session, cu: CurrentUser, ip: str | None) -> None:
    row = db.get(SystemSetting, KEY)
    if row is not None:
        row.value, row.updated_by = None, cu.id
    audit.record(db, "settings_change", user=cu.user, ip=ip, entity_type="system_settings",
                 entity_label="رمز استعادة كلمة المرور", note="تم إلغاء رمز الاستعادة")
    db.commit()


def recover(db: Session, request: Request, username: str, code: str, new_password: str) -> None:
    s = get_settings()
    uname = (username or "").strip().lower()[:50]
    ip = client_ip(request)
    now = utcnow()
    since = now - timedelta(minutes=s.login_lockout_minutes)
    failures = db.scalar(select(func.count()).select_from(LoginAttempt).where(
        LoginAttempt.username.like(f"{TAG}%"), LoginAttempt.succeeded.is_(False),
        LoginAttempt.attempted_at >= since)) or 0
    if failures >= RECOVERY_MAX_FAILURES:
        audit.record(db, "password_recovery", username=uname, ip=ip, succeeded=False, note="blocked")
        db.commit()
        raise TooManyRequests(f"تم إيقاف الاستعادة مؤقتا بسبب تكرار المحاولات الخاطئة. حاول بعد {s.login_lockout_minutes} دقيقة.")
    row = db.get(SystemSetting, KEY)
    if not (row and row.value):
        raise AppError("لم يُضبط رمز استعادة في هذا النظام. اطلب من مدير النظام إعادة تعيين كلمة المرور.",
                       code="recovery_not_set", status_code=409)
    user = db.scalar(select(User).where(User.username == uname))
    code_ok = verify_password(row.value, (code or "").strip())
    if not code_ok or user is None or not user.is_active or user.archived_at is not None:
        db.add(LoginAttempt(username=f"{TAG}{uname}"[:60], ip_address=ip, succeeded=False))
        audit.record(db, "password_recovery", username=uname, ip=ip, succeeded=False,
                     note="bad_code" if not code_ok else "unknown_or_inactive_user")
        db.commit()
        raise AppError(FAILED, code="recovery_failed", status_code=400)
    errors = password_policy_errors(new_password, user.username)
    if errors:
        raise AppError(" ".join(errors), code="weak_password", status_code=422)
    user.password_hash = hash_password(new_password)
    user.password_changed_at = now
    user.must_change_password = False
    user.failed_login_count = 0
    user.locked_until = None
    user.updated_by = user.id
    revoke_user_sessions(db, user.id, "password_recovery")
    db.add(LoginAttempt(username=f"{TAG}{uname}"[:60], ip_address=ip, succeeded=True))
    audit.record(db, "password_recovery", user=user, ip=ip, entity_type="user", entity_id=user.id,
                 entity_label=user.full_name, note="تم تعيين كلمة مرور جديدة برمز الاستعادة")
    db.commit()
