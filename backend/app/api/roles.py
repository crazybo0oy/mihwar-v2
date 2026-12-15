from fastapi import APIRouter, Depends, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, Conflict, NotFound
from app.models.base import utcnow
from app.models.identity import Permission, Role, RolePermission, User, UserRole
from app.schemas.rbac import PermissionOut, RoleDetailOut, RolePermissionsUpdate
from app.security.catalog import ADMIN_ROLE
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import audit

router = APIRouter(tags=["الأدوار والصلاحيات"])


def _role_out(db: Session, role: Role) -> RoleDetailOut:
    count = db.scalar(
        select(func.count()).select_from(UserRole).join(User, User.id == UserRole.user_id)
        .where(UserRole.role_id == role.id, User.archived_at.is_(None))
    ) or 0
    return RoleDetailOut(
        id=role.id, code=role.code, name_ar=role.name_ar, name_en=role.name_en, description=role.description,
        is_system=role.is_system, permissions=sorted(p.code for p in role.permissions), user_count=count,
        version=role.version, editable=role.code != ADMIN_ROLE,
    )


@router.get("/permissions", response_model=list[PermissionOut], summary="قائمة الصلاحيات")
def list_permissions(_: CurrentUser = Depends(require_permission("users.view", "users.manage", "roles.manage")),
                     db: Session = Depends(get_db)):
    return list(db.scalars(select(Permission).order_by(Permission.sort_order)))


@router.get("/roles", response_model=list[RoleDetailOut], summary="قائمة الأدوار")
def list_roles(_: CurrentUser = Depends(require_permission("users.view", "users.manage", "roles.manage")),
               db: Session = Depends(get_db)):
    roles = db.scalars(select(Role).where(Role.archived_at.is_(None)).order_by(Role.sort_order))
    return [_role_out(db, r) for r in roles]


@router.put("/roles/{code}/permissions", response_model=RoleDetailOut, summary="تعديل صلاحيات دور")
def update_role_permissions(code: str, data: RolePermissionsUpdate, request: Request,
                            cu: CurrentUser = Depends(require_permission("roles.manage")),
                            db: Session = Depends(get_db)):
    role = db.scalar(select(Role).where(Role.code == code, Role.archived_at.is_(None)))
    if role is None:
        raise NotFound("الدور غير موجود.")
    if role.code == ADMIN_ROLE:
        raise AppError("صلاحيات دور مدير النظام ثابتة ولا يمكن تعديلها.", code="locked_role", status_code=422)
    if role.version != data.version:
        raise Conflict("تم تعديل هذا الدور من مستخدم آخر. يرجى تحديث الصفحة.", code="version_conflict")
    wanted = sorted(set(data.permissions))
    perms = list(db.scalars(select(Permission).where(Permission.code.in_(wanted))))
    if len(perms) != len(wanted):
        raise AppError("صلاحية غير معروفة.", code="unknown_permission", status_code=422)
    before = sorted(p.code for p in role.permissions)
    db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id, granted_by=cu.id))
    role.updated_at = utcnow()
    role.updated_by = cu.id
    db.flush()
    db.expire(role, ["permissions"])
    added = sorted(set(wanted) - set(before))
    removed = sorted(set(before) - set(wanted))
    if added or removed:
        audit.record(db, "permission_change", user=cu.user, ip=client_ip(request), entity_type="role",
                     entity_id=role.id, entity_label=role.name_ar, changes={"added": added, "removed": removed})
    db.commit()
    return _role_out(db, role)
