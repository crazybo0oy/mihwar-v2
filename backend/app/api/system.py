from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, get_settings
from app.core.database import get_db
from app.models.base import utcnow
from app.models.identity import LoginAttempt, Role, User, UserSession
from app.models.organization import Department
from app.models.system import AuditLog, SystemSetting
from app.schemas.system import DepartmentOut, SystemStatusOut
from app.security.deps import CurrentUser, get_current_user, require_permission

router = APIRouter(tags=["النظام"])


@router.get("/health", summary="فحص جاهزية الخدمة")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/public-settings", summary="إعدادات الهوية العامة")
def public_settings(db: Session = Depends(get_db)):
    rows = db.scalars(select(SystemSetting).where(SystemSetting.is_public.is_(True)))
    return {r.key: r.value for r in rows}


@router.get("/system/status", response_model=SystemStatusOut, summary="حالة النظام")
def system_status(_: CurrentUser = Depends(require_permission("dashboard.view")), db: Session = Depends(get_db)):
    now = utcnow()
    week = now - timedelta(days=7)
    s = get_settings()
    db_version = db.scalar(text("SHOW server_version"))
    try:
        revision = db.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:  # noqa: BLE001
        db.rollback()
        revision = None
    idle_cut = now - timedelta(minutes=s.session_idle_minutes)
    return SystemStatusOut(
        version=APP_VERSION,
        environment=s.environment,
        database_ok=True,
        database_version=db_version,
        server_time=now,
        display_timezone=s.display_timezone,
        users_total=db.scalar(select(func.count()).select_from(User).where(User.archived_at.is_(None))) or 0,
        users_active=db.scalar(select(func.count()).select_from(User).where(
            User.archived_at.is_(None), User.is_active.is_(True))) or 0,
        roles_total=db.scalar(select(func.count()).select_from(Role).where(Role.archived_at.is_(None))) or 0,
        active_sessions=db.scalar(select(func.count()).select_from(UserSession).where(
            UserSession.revoked_at.is_(None), UserSession.expires_at > now, UserSession.last_seen_at > idle_cut)) or 0,
        logins_last_7_days=db.scalar(select(func.count()).select_from(LoginAttempt).where(
            LoginAttempt.succeeded.is_(True), LoginAttempt.attempted_at >= week)) or 0,
        failed_logins_last_7_days=db.scalar(select(func.count()).select_from(LoginAttempt).where(
            LoginAttempt.succeeded.is_(False), LoginAttempt.attempted_at >= week)) or 0,
        audit_entries_total=db.scalar(select(func.count()).select_from(AuditLog)) or 0,
        migration_revision=revision,
    )


@router.get("/departments", response_model=list[DepartmentOut], summary="الهيكل التنظيمي")
def list_departments(_: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(Department).where(Department.archived_at.is_(None)).order_by(Department.level_code, Department.name_ar)
    return list(db.scalars(q))
