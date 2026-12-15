"""FastAPI dependencies: authentication, CSRF and permission enforcement."""
import secrets
from dataclasses import dataclass, field
from datetime import timedelta

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError, Forbidden, Unauthorized
from app.models.base import utcnow
from app.models.identity import User, UserSession
from app.security.sessions import find_session, session_state

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@dataclass
class CurrentUser:
    user: User
    session: UserSession
    permissions: set[str] = field(default_factory=set)
    role_codes: list[str] = field(default_factory=list)

    @property
    def id(self):
        return self.user.id

    def has(self, *codes: str) -> bool:
        return any(c in self.permissions for c in codes)


def _load_current(request: Request, db: Session) -> CurrentUser:
    s = get_settings()
    token = request.cookies.get(s.session_cookie_name)
    if not token:
        raise Unauthorized("يلزم تسجيل الدخول.")
    sess = find_session(db, token)
    if sess is None:
        raise Unauthorized("يلزم تسجيل الدخول.")
    reason = session_state(sess)
    if reason:
        if sess.revoked_at is None:
            sess.revoked_at = utcnow()
            sess.revoke_reason = reason
            db.commit()
        raise Unauthorized("انتهت الجلسة. يرجى تسجيل الدخول مرة أخرى.", code="session_expired")

    user = db.get(User, sess.user_id)
    if user is None or not user.is_active or user.archived_at is not None:
        sess.revoked_at = utcnow()
        sess.revoke_reason = "user_disabled"
        db.commit()
        raise Unauthorized("يلزم تسجيل الدخول.")

    if request.method not in SAFE_METHODS:
        header = request.headers.get("x-csrf-token", "")
        if not header or not secrets.compare_digest(header, sess.csrf_token):
            raise Forbidden("رمز الحماية غير صالح. يرجى تحديث الصفحة.", code="csrf_failed")

    now = utcnow()
    # Sliding idle timeout; limit write frequency.
    if now - sess.last_seen_at > timedelta(seconds=30):
        sess.last_seen_at = now
        db.commit()

    return _load_permissions(user, sess)


def _load_permissions(user: User, sess: UserSession) -> CurrentUser:
    perms: set[str] = set()
    role_codes: list[str] = []
    for role in user.roles:
        if role.archived_at is not None:
            continue
        role_codes.append(role.code)
        perms.update(p.code for p in role.permissions)
    return CurrentUser(user=user, session=sess, permissions=perms, role_codes=role_codes)


def get_current_user_any(request: Request, db: Session = Depends(get_db)) -> CurrentUser:
    """Authenticated user, even if a password change is pending."""
    return _load_current(request, db)


def get_current_user(cu: CurrentUser = Depends(get_current_user_any)) -> CurrentUser:
    if cu.user.must_change_password:
        raise AppError("يجب تغيير كلمة المرور قبل المتابعة.", code="password_change_required", status_code=403)
    return cu


def require_permission(*codes: str):
    """Allow the request if the user holds ANY of the given permission codes."""

    def _dep(cu: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not cu.has(*codes):
            raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")
        return cu

    return _dep
