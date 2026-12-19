import base64
import os
import subprocess
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, get_settings
from app.core.database import get_db
from app.models.base import utcnow
from app.models.identity import LoginAttempt, Role, User, UserSession
from app.models.system import AuditLog, SystemSetting
from app.schemas.system import SystemStatusOut
from app.core.errors import Conflict, Forbidden
from app.security.catalog import ADMIN_ROLE
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import audit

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


# ------------------------------------------------------------------ 2.1.0: in-app restart ("update system")
_RESTART_SCRIPT = Path(__file__).resolve().parents[3] / "deployment" / "windows-native" / "restart.ps1"


def _restart_available() -> bool:
    return os.name == "nt" and _RESTART_SCRIPT.is_file()


def _admin_only(cu: CurrentUser) -> None:
    if ADMIN_ROLE not in cu.role_codes:
        raise Forbidden("هذا الإجراء لمدير النظام فقط.")


@router.get("/system/restart", summary="هل يمكن تحديث النظام من داخله (2.1.0)")
def restart_info(cu: CurrentUser = Depends(require_permission("settings.manage"))):
    _admin_only(cu)
    return {"available": _restart_available()}


@router.post("/system/restart", summary="إعادة تشغيل النظام وتطبيق التحديثات (2.1.0)")
def restart(request: Request, cu: CurrentUser = Depends(require_permission("settings.manage")),
            db: Session = Depends(get_db)):
    """Native Windows mode only: starts restart.ps1 detached (stop, then start, which applies database
    updates). The browser waits for /api/health and reloads."""
    _admin_only(cu)
    if not _restart_available():
        raise Conflict("التحديث من داخل النظام متاح فقط عند تشغيل محور على Windows دون Docker.",
                       code="restart_unavailable")
    audit.record(db, "restart", user=cu.user, entity_type="system", entity_label="تحديث النظام وإعادة تشغيله",
                 ip=client_ip(request))
    db.commit()
    script = str(_RESTART_SCRIPT).replace("'", "''")
    # Run as a one-off scheduled task: the server may itself run inside a Windows job (the MIHWAR2 autostart
    # task), and ending the server ends every process of that job, even ones started with Start-Process.
    # A task started by the Task Scheduler is outside that job. Start-Process stays as the fallback.
    # -EncodedCommand avoids any quoting problems in the path.
    command = (
        f"$s = '{script}'; "
        "$tr = 'powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"' + $s + '\"'; "
        "schtasks.exe /Create /F /TN 'MIHWAR2-Restart' /SC ONCE /ST 23:59 /TR $tr | Out-Null; "
        "if ($LASTEXITCODE -eq 0) { schtasks.exe /Run /TN 'MIHWAR2-Restart' | Out-Null } "
        "if ($LASTEXITCODE -ne 0) { Start-Process powershell -WindowStyle Hidden -ArgumentList "
        "@('-NoProfile','-ExecutionPolicy','Bypass','-File',('\"' + $s + '\"')) }")
    encoded = base64.b64encode(command.encode("utf-16-le")).decode("ascii")
    subprocess.Popen(  # noqa: S603,S607
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), close_fds=True)
    return {"status": "restarting"}
