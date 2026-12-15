from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.system import AuditLog
from app.repositories.users import paginate
from app.schemas.common import Page
from app.schemas.system import AuditLogOut
from app.security.deps import CurrentUser, require_permission

router = APIRouter(prefix="/audit-logs", tags=["سجل التدقيق"])


def _local_day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=ZoneInfo(get_settings().display_timezone))


@router.get("", response_model=Page[AuditLogOut], summary="سجل التدقيق")
def list_audit(
    action: str | None = Query(None, max_length=50),
    username: str | None = Query(None, max_length=60),
    entity_type: str | None = Query(None, max_length=50),
    succeeded: bool | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    _: CurrentUser = Depends(require_permission("audit.view")),
    db: Session = Depends(get_db),
):
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action == action)
    if username:
        q = q.where(func.lower(AuditLog.username).like(f"%{username.strip().lower()}%"))
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    if succeeded is not None:
        q = q.where(AuditLog.succeeded.is_(succeeded))
    if date_from:
        q = q.where(AuditLog.occurred_at >= _local_day_start(date_from))
    if date_to:
        q = q.where(AuditLog.occurred_at < _local_day_start(date_to + timedelta(days=1)))
    rows, total = paginate(db, q, page, page_size, [AuditLog.occurred_at.desc(), AuditLog.id])
    return Page(items=rows, total=total, page=page, page_size=page_size)


@router.get("/actions", summary="أنواع العمليات المسجلة")
def audit_actions(_: CurrentUser = Depends(require_permission("audit.view")), db: Session = Depends(get_db)):
    return sorted(db.scalars(select(AuditLog.action).distinct()))
