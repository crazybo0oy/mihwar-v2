"""User management business rules."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models.base import utcnow
from app.models.identity import Permission, Role, RolePermission, User, UserRole
from app.models.organization import Department
from app.repositories.users import active_admin_count
from app.security.deps import CurrentUser
from app.security.passwords import hash_password, password_policy_errors
from app.security.sessions import revoke_user_sessions
from app.services import audit
from app.services.notifications import notify

TRACKED = ("full_name", "email", "job_title", "phone", "department_id", "is_active")


def snapshot(user: User) -> dict:
    d = {k: getattr(user, k) for k in TRACKED}
    d["department_id"] = str(d["department_id"]) if d["department_id"] else None
    d["roles"] = sorted(r.code for r in user.roles)
    return d


def get_user(db: Session, user_id) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("المستخدم غير موجود.")
    return user


def _check_version(obj, version: int) -> None:
    if obj.version != version:
        raise Conflict("تم تعديل هذا السجل من مستخدم آخر. يرجى تحديث الصفحة وإعادة المحاولة.", code="version_conflict")


def _resolve_roles(db: Session, codes: list[str]) -> list[Role]:
    codes = sorted(set(codes))
    roles = list(db.scalars(select(Role).where(Role.code.in_(codes), Role.archived_at.is_(None))))
    if len(roles) != len(codes):
        raise AppError("دور غير معروف.", code="unknown_role", status_code=422)
    return roles


def _check_department(db: Session, dep_id) -> None:
    if dep_id is None:
        return
    dep = db.get(Department, dep_id)
    if dep is None or dep.archived_at is not None:
        raise AppError("الجهة التنظيمية غير موجودة.", code="unknown_department", status_code=422)


def _set_roles(db: Session, user: User, roles: list[Role], actor: CurrentUser) -> None:
    db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    for r in roles:
        db.add(UserRole(user_id=user.id, role_id=r.id, assigned_by=actor.id))
    db.flush()
    db.expire(user, ["roles"])


def create_user(db: Session, data, actor: CurrentUser, ip: str | None) -> User:
    if db.scalar(select(User.id).where(User.username == data.username)):
        raise Conflict("اسم المستخدم مستخدم مسبقا.", code="duplicate_username")
    errors = password_policy_errors(data.password, data.username)
    if errors:
        raise AppError(" ".join(errors), code="weak_password", status_code=422)
    _check_department(db, data.department_id)
    roles = _resolve_roles(db, data.role_codes)
    if roles and any(r.code == "admin" for r in roles) and not actor.has("roles.manage"):
        raise AppError("لا يمكنك منح دور مدير النظام.", code="forbidden_role", status_code=403)
    user = User(
        username=data.username, full_name=data.full_name, email=data.email, job_title=data.job_title,
        phone=data.phone, department_id=data.department_id, is_active=data.is_active,
        password_hash=hash_password(data.password), must_change_password=data.must_change_password,
        password_changed_at=utcnow(), created_by=actor.id, updated_by=actor.id,
    )
    db.add(user)
    db.flush()
    _set_roles(db, user, roles, actor)
    audit.record(db, "create", user=actor.user, ip=ip, entity_type="user", entity_id=user.id,
                 entity_label=user.full_name, changes={"after": snapshot(user)})
    notify(db, user.id, "account_created", "مرحبا بك في نظام محور",
           "تم إنشاء حسابك. يرجى مراجعة بياناتك وتغيير كلمة المرور المؤقتة.", link="#/profile")
    db.commit()
    return user


def update_user(db: Session, user: User, data, actor: CurrentUser, ip: str | None) -> User:
    _check_version(user, data.version)
    before = snapshot(user)
    if user.id == actor.id and not data.is_active:
        raise AppError("لا يمكنك تعطيل حسابك.", code="self_deactivate", status_code=422)
    _check_department(db, data.department_id)
    roles_changed = False
    if data.role_codes is not None:
        roles = _resolve_roles(db, data.role_codes)
        new_codes = {r.code for r in roles}
        old_codes = set(before["roles"])
        if new_codes != old_codes:
            if ("admin" in new_codes) != ("admin" in old_codes) and not actor.has("roles.manage"):
                raise AppError("لا يمكنك تعديل دور مدير النظام.", code="forbidden_role", status_code=403)
            if "admin" in old_codes and "admin" not in new_codes and active_admin_count(db, user.id) == 0:
                raise AppError("لا يمكن إزالة آخر مدير نظام فعال.", code="last_admin", status_code=422)
            # Roles are written before the user row so that the row is updated (and versioned) once.
            _set_roles(db, user, roles, actor)
            roles_changed = True
    for k in TRACKED:
        setattr(user, k, getattr(data, k))
    user.updated_by = actor.id
    if roles_changed:
        user.updated_at = utcnow()  # guarantees a version bump when only roles changed
    if not data.is_active and before["is_active"]:
        if "admin" in before["roles"] and active_admin_count(db, user.id) == 0:
            raise AppError("لا يمكن تعطيل آخر مدير نظام فعال.", code="last_admin", status_code=422)
        revoke_user_sessions(db, user.id, "deactivated")
    db.flush()
    after = snapshot(user)
    changes = audit.diff(before, after)
    if changes:
        action = "role_change" if set(changes) == {"roles"} else "update"
        audit.record(db, action, user=actor.user, ip=ip, entity_type="user", entity_id=user.id,
                     entity_label=user.full_name, changes=changes)
    db.commit()
    return user


def archive_user(db: Session, user: User, version: int, actor: CurrentUser, ip: str | None) -> User:
    _check_version(user, version)
    if user.id == actor.id:
        raise AppError("لا يمكنك أرشفة حسابك.", code="self_archive", status_code=422)
    if user.archived_at is not None:
        raise Conflict("المستخدم مؤرشف مسبقا.")
    if any(r.code == "admin" for r in user.roles) and active_admin_count(db, user.id) == 0:
        raise AppError("لا يمكن أرشفة آخر مدير نظام فعال.", code="last_admin", status_code=422)
    user.archived_at = utcnow()
    user.archived_by = actor.id
    user.updated_by = actor.id
    revoke_user_sessions(db, user.id, "archived")
    audit.record(db, "archive", user=actor.user, ip=ip, entity_type="user", entity_id=user.id, entity_label=user.full_name)
    db.commit()
    return user


def restore_user(db: Session, user: User, version: int, actor: CurrentUser, ip: str | None) -> User:
    _check_version(user, version)
    if user.archived_at is None:
        raise Conflict("المستخدم غير مؤرشف.")
    user.archived_at = None
    user.archived_by = None
    user.updated_by = actor.id
    audit.record(db, "restore", user=actor.user, ip=ip, entity_type="user", entity_id=user.id, entity_label=user.full_name)
    db.commit()
    return user


def reset_password(db: Session, user: User, data, actor: CurrentUser, ip: str | None) -> None:
    errors = password_policy_errors(data.new_password, user.username)
    if errors:
        raise AppError(" ".join(errors), code="weak_password", status_code=422)
    user.password_hash = hash_password(data.new_password)
    user.password_changed_at = utcnow()
    user.must_change_password = data.must_change_password
    user.failed_login_count = 0
    user.locked_until = None
    user.updated_by = actor.id
    revoke_user_sessions(db, user.id, "password_reset")
    audit.record(db, "password_reset", user=actor.user, ip=ip, entity_type="user", entity_id=user.id,
                 entity_label=user.full_name)
    db.commit()


def unlock_user(db: Session, user: User, actor: CurrentUser, ip: str | None) -> None:
    user.failed_login_count = 0
    user.locked_until = None
    user.updated_by = actor.id
    audit.record(db, "unlock", user=actor.user, ip=ip, entity_type="user", entity_id=user.id, entity_label=user.full_name)
    db.commit()


# ------------------------------------------------------------------ 2.1.0: per-user screens and actions
PERSONAL_PREFIX = "u-"


def personal_code(user: User) -> str:
    return PERSONAL_PREFIX + user.id.hex[:12]


def set_permissions(db: Session, user: User, codes: list[str], version: int, actor: CurrentUser,
                    ip: str | None) -> User:
    """The user's own permission set: kept in a personal role (code u-xxxx) that replaces the user's roles."""
    _check_version(user, version)
    if any(r.code == "admin" for r in user.roles):
        raise AppError("مدير النظام يملك جميع الصلاحيات ولا تحدد له صلاحيات خاصة.", code="admin_all", status_code=422)
    if user.id == actor.id:
        raise AppError("لا يمكنك تعديل صلاحياتك بنفسك.", code="self_permissions", status_code=422)
    wanted = sorted(set(codes))
    perms = list(db.scalars(select(Permission).where(Permission.code.in_(wanted))))
    if len(perms) != len(wanted):
        raise AppError("صلاحية غير معروفة.", code="unknown_permission", status_code=422)
    before = sorted({p.code for r in user.roles for p in r.permissions})
    code = personal_code(user)
    role = db.scalar(select(Role).where(Role.code == code))
    name = f"صلاحيات خاصة – {user.full_name}"[:100]
    if role is None:
        role = Role(code=code, name_ar=name, name_en=f"Custom – {user.username}"[:100], is_system=False,
                    sort_order=900, description="صلاحيات هذا المستخدم وحده (تعدل من شاشة المستخدمين).",
                    created_by=actor.id, updated_by=actor.id)
        db.add(role)
        db.flush()
    else:
        role.name_ar, role.archived_at, role.updated_by = name, None, actor.id
    db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    for p in perms:
        db.add(RolePermission(role_id=role.id, permission_id=p.id, granted_by=actor.id))
    db.flush()
    db.expire(role, ["permissions"])
    _set_roles(db, user, [role], actor)
    user.updated_at = utcnow()
    user.updated_by = actor.id
    db.flush()
    added, removed = sorted(set(wanted) - set(before)), sorted(set(before) - set(wanted))
    audit.record(db, "permission_change", user=actor.user, ip=ip, entity_type="user", entity_id=user.id,
                 entity_label=user.full_name, changes={"added": added, "removed": removed})
    db.commit()
    return user
