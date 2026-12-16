from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFound
from app.models.base import utcnow
from app.models.system import Notification
from app.schemas.common import Message
from app.schemas.system import NotificationOut, NotificationsOut
from app.security.deps import CurrentUser, get_current_user

router = APIRouter(prefix="/notifications", tags=["الإشعارات"])


def _unread(db: Session, user_id) -> int:
    return db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user_id, Notification.is_read.is_(False))) or 0


@router.get("", response_model=NotificationsOut, summary="إشعاراتي")
def my_notifications(unread_only: bool = False, limit: int = Query(20, ge=1, le=100),
                     cu: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.workflow import run_due_notifications
    run_due_notifications(db)
    q = select(Notification).where(Notification.user_id == cu.id)
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    items = list(db.scalars(q.order_by(Notification.created_at.desc()).limit(limit)))
    return NotificationsOut(items=items, unread_count=_unread(db, cu.id))


@router.post("/{notification_id}/read", response_model=Message, summary="تحديد إشعار كمقروء")
def mark_read(notification_id: UUID, cu: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != cu.id:  # never reveal other users' notifications
        raise NotFound("الإشعار غير موجود.")
    if not n.is_read:
        n.is_read, n.read_at = True, utcnow()
        db.commit()
    return Message(message="تم.")


@router.post("/read-all", response_model=Message, summary="تحديد جميع الإشعارات كمقروءة")
def mark_all_read(cu: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == cu.id, Notification.is_read.is_(False))
               .values(is_read=True, read_at=utcnow()))
    db.commit()
    return Message(message="تم.")
