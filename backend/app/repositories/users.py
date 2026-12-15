"""Read queries for users."""
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.models.identity import Role, User, UserRole


def user_query(search: str | None = None, role_code: str | None = None, status: str | None = None) -> Select:
    q = select(User)
    if search:
        term = f"%{search.strip().lower()}%"
        q = q.where(or_(
            func.lower(User.username).like(term),
            func.lower(User.full_name).like(term),
            func.lower(func.coalesce(User.email, "")).like(term),
            func.lower(func.coalesce(User.job_title, "")).like(term),
        ))
    if role_code:
        q = q.where(User.id.in_(
            select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.code == role_code)
        ))
    if status == "active":
        q = q.where(User.archived_at.is_(None), User.is_active.is_(True))
    elif status == "inactive":
        q = q.where(User.archived_at.is_(None), User.is_active.is_(False))
    elif status == "archived":
        q = q.where(User.archived_at.is_not(None))
    elif status != "all":
        q = q.where(User.archived_at.is_(None))
    return q


def paginate(db: Session, q: Select, page: int, page_size: int, order_by) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0
    rows = list(db.scalars(q.order_by(*order_by).offset((page - 1) * page_size).limit(page_size)))
    return rows, total


def active_admin_count(db: Session, exclude_user_id=None) -> int:
    q = (
        select(func.count(func.distinct(User.id)))
        .select_from(User)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == "admin", User.is_active.is_(True), User.archived_at.is_(None))
    )
    if exclude_user_id is not None:
        q = q.where(User.id != exclude_user_id)
    return db.scalar(q) or 0
