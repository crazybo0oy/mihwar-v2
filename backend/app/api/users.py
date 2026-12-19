from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import Forbidden
from app.models.identity import User
from app.repositories.users import paginate, user_query
from app.schemas.common import Message, Page
from app.schemas.users import PasswordReset, RoleOut, UserCreate, UserOut, UserUpdate, VersionIn
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import users as svc

router = APIRouter(prefix="/users", tags=["المستخدمون"])


def to_out(u: User) -> UserOut:
    return UserOut(
        id=u.id, username=u.username, full_name=u.full_name, email=u.email, job_title=u.job_title, phone=u.phone,
        department_id=u.department_id, department_name=u.department.name_ar if u.department else None,
        is_active=u.is_active, is_demo=u.is_demo, must_change_password=u.must_change_password,
        last_login_at=u.last_login_at, locked_until=u.locked_until,
        roles=[RoleOut(code=r.code, name_ar=r.name_ar) for r in u.roles],
        created_at=u.created_at, updated_at=u.updated_at, archived_at=u.archived_at, version=u.version,
    )


SORTS = {
    "full_name": User.full_name, "username": User.username, "created_at": User.created_at,
    "last_login_at": User.last_login_at,
}


@router.get("", response_model=Page[UserOut], summary="قائمة المستخدمين")
def list_users(
    search: str | None = Query(None, max_length=100),
    role: str | None = Query(None, max_length=50),
    status: str = Query("current", pattern="^(current|active|inactive|archived|all)$"),
    sort: str = Query("full_name", pattern="^-?(full_name|username|created_at|last_login_at)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: CurrentUser = Depends(require_permission("users.view", "users.manage")),
    db: Session = Depends(get_db),
):
    col = SORTS[sort.lstrip("-")]
    order = [col.desc().nulls_last() if sort.startswith("-") else col.asc().nulls_last(), User.id]
    rows, total = paginate(db, user_query(search, role, status), page, page_size, order)
    return Page(items=[to_out(u) for u in rows], total=total, page=page, page_size=page_size)


@router.get("/{user_id}", response_model=UserOut, summary="بيانات مستخدم")
def get_user(user_id: UUID, _: CurrentUser = Depends(require_permission("users.view", "users.manage")),
             db: Session = Depends(get_db)):
    return to_out(svc.get_user(db, user_id))


@router.post("", response_model=UserOut, status_code=201, summary="إضافة مستخدم")
def create_user(data: UserCreate, request: Request, cu: CurrentUser = Depends(require_permission("users.manage")),
                db: Session = Depends(get_db)):
    return to_out(svc.create_user(db, data, cu, client_ip(request)))


@router.put("/{user_id}", response_model=UserOut, summary="تعديل مستخدم")
def update_user(user_id: UUID, data: UserUpdate, request: Request,
                cu: CurrentUser = Depends(require_permission("users.manage")), db: Session = Depends(get_db)):
    user = svc.get_user(db, user_id)
    return to_out(svc.update_user(db, user, data, cu, client_ip(request)))


@router.post("/{user_id}/archive", response_model=UserOut, summary="أرشفة مستخدم")
def archive_user(user_id: UUID, data: VersionIn, request: Request,
                 cu: CurrentUser = Depends(require_permission("users.manage")), db: Session = Depends(get_db)):
    return to_out(svc.archive_user(db, svc.get_user(db, user_id), data.version, cu, client_ip(request)))


@router.post("/{user_id}/restore", response_model=UserOut, summary="استعادة مستخدم")
def restore_user(user_id: UUID, data: VersionIn, request: Request,
                 cu: CurrentUser = Depends(require_permission("users.manage")), db: Session = Depends(get_db)):
    return to_out(svc.restore_user(db, svc.get_user(db, user_id), data.version, cu, client_ip(request)))


@router.post("/{user_id}/reset-password", response_model=Message, summary="تعيين كلمة مرور مؤقتة")
def reset_password(user_id: UUID, data: PasswordReset, request: Request,
                   cu: CurrentUser = Depends(require_permission("users.manage")), db: Session = Depends(get_db)):
    svc.reset_password(db, svc.get_user(db, user_id), data, cu, client_ip(request))
    return Message(message="تم تعيين كلمة المرور وإنهاء جلسات المستخدم.")


@router.post("/{user_id}/unlock", response_model=Message, summary="إلغاء قفل الدخول")
def unlock_user(user_id: UUID, request: Request,
                cu: CurrentUser = Depends(require_permission("users.manage")), db: Session = Depends(get_db)):
    svc.unlock_user(db, svc.get_user(db, user_id), cu, client_ip(request))
    return Message(message="تم إلغاء قفل الحساب.")


class UserPermissionsIn(BaseModel):
    permissions: list[str] = Field(default_factory=list, max_length=200)
    version: int = Field(ge=0)


@router.put("/{user_id}/permissions", response_model=UserOut, summary="شاشات وصلاحيات مستخدم بعينه (2.1.0)")
def set_user_permissions(user_id: UUID, data: UserPermissionsIn, request: Request,
                         cu: CurrentUser = Depends(require_permission("roles.manage")),
                         db: Session = Depends(get_db)):
    if not cu.has("users.manage"):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")
    user = svc.get_user(db, user_id)
    return to_out(svc.set_permissions(db, user, data.permissions, data.version, cu, client_ip(request)))
