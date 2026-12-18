"""Idempotent bootstrap: permission catalog, system roles, default settings, first admin."""
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.identity import Permission, Role, RolePermission, User, UserRole
from app.models.organization import ReferenceData
from app.models.system import SystemSetting
from app.security.catalog import ADMIN_ROLE, PERMISSIONS, RELEASE_COMPANIONS, RELEASE_INHERITS, ROLES
from app.security.passwords import hash_password, password_policy_errors
from app.services import audit
from app.services.reference_catalog import SYSTEM_OPTIONS
from app.services.srs_catalog import FIXED_EN as SRS_FIXED_EN

log = logging.getLogger("mihwar")

# key -> (value, type, group, Arabic label, public)
DEFAULT_SETTINGS: dict[str, tuple[str, str, str, str, bool]] = {
    "system_name_ar": ("محور", "string", "identity", "اسم النظام بالعربية", True),
    "system_name_en": ("MIHWAR", "string", "identity", "اسم النظام بالإنجليزية", True),
    "system_subtitle": ("سجل السيناريوهات الافتراضية", "string", "identity", "الاسم التفصيلي", True),
    "organization_name": ("مركز التدريب الافتراضي", "string", "identity", "الجهة المستفيدة", True),
    "login_notice": (
        "هذا النظام مخصص للاستخدام المصرح به فقط، وتخضع جميع العمليات للتسجيل في سجل التدقيق.",
        "string", "identity", "النص التعريفي في صفحة الدخول", True,
    ),
    "reference_prefix": ("MIH-SC", "string", "scenarios", "بادئة الرقم المرجعي للسيناريو", False),
    "display_timezone": ("Asia/Dubai", "string", "general", "المنطقة الزمنية للعرض", True),
    # 2.0.0: separation of duties for request approval: off | warn (default) | enforce
    "sod_request_approval": ("warn", "string", "workflow", "فصل المهام في اعتماد طلبات التصميم", False),
}


def sync_rbac(db: Session) -> None:
    existing = {p.code: p for p in db.scalars(select(Permission))}
    upgrade = bool(existing)  # an installation that already had permissions before this sync
    introduced: set[str] = set()
    for i, (code, module, name_ar) in enumerate(PERMISSIONS):
        p = existing.get(code)
        if p is None:
            p = Permission(code=code, module=module, name_ar=name_ar, sort_order=i)
            db.add(p)
            existing[code] = p
            introduced.add(code)
        else:
            p.module, p.name_ar, p.sort_order = module, name_ar, i
    db.flush()

    roles = {r.code: r for r in db.scalars(select(Role))}
    for i, (code, (name_ar, name_en, desc, perms)) in enumerate(ROLES.items()):
        role = roles.get(code)
        created = role is None
        if created:
            role = Role(code=code, name_ar=name_ar, name_en=name_en, description=desc, is_system=True, sort_order=i)
            db.add(role)
            db.flush()
        current = set(db.scalars(select(RolePermission.permission_id).where(RolePermission.role_id == role.id)))
        # New roles get their defaults; the admin role always holds every permission.
        if created or code == ADMIN_ROLE:
            wanted = perms
        elif upgrade:
            # permissions introduced by a new release reach the existing roles that hold them by default
            wanted = [c for c in perms if c in introduced]
            for c in list(wanted):
                wanted += [x for x in RELEASE_COMPANIONS.get(c, ()) if x in perms]
        else:
            wanted = []
        for pcode in dict.fromkeys(wanted):
            pid = existing[pcode].id
            if pid not in current:
                db.add(RolePermission(role_id=role.id, permission_id=pid))
    db.flush()
    if upgrade:
        for new, old in RELEASE_INHERITS.items():
            if new not in introduced or old not in existing:
                continue
            holders = set(db.scalars(select(RolePermission.role_id).where(
                RolePermission.permission_id == existing[old].id)))
            have = set(db.scalars(select(RolePermission.role_id).where(
                RolePermission.permission_id == existing[new].id)))
            for rid in holders - have:
                db.add(RolePermission(role_id=rid, permission_id=existing[new].id))
        db.flush()


def sync_settings(db: Session) -> None:
    have = set(db.scalars(select(SystemSetting.key)))
    for key, (value, vtype, group, label, public) in DEFAULT_SETTINGS.items():
        if key not in have:
            db.add(SystemSetting(key=key, value=value, value_type=vtype, group_code=group, label_ar=label, is_public=public))
    db.flush()


def ensure_initial_admin(db: Session) -> str | None:
    """Create the first administrator only when no user exists. Returns the username or None."""
    if (db.scalar(select(func.count()).select_from(User)) or 0) > 0:
        return None
    s = get_settings()
    if not s.initial_admin_password:
        log.warning("No users exist and MIHWAR_INITIAL_ADMIN_PASSWORD is not set; no administrator created.")
        return None
    username = s.initial_admin_username.strip().lower()
    errors = password_policy_errors(s.initial_admin_password, username)
    if errors:
        raise SystemExit("MIHWAR_INITIAL_ADMIN_PASSWORD does not meet the password policy: " + " ".join(errors))
    user = User(
        username=username, full_name=s.initial_admin_full_name,
        password_hash=hash_password(s.initial_admin_password), must_change_password=True,
    )
    db.add(user)
    db.flush()
    admin_role = db.scalar(select(Role).where(Role.code == ADMIN_ROLE))
    db.add(UserRole(user_id=user.id, role_id=admin_role.id))
    audit.record(db, "create", username="system", entity_type="user", entity_id=user.id,
                 entity_label=user.full_name, note="initial administrator")
    db.flush()
    return username


def sync_reference_data(db: Session) -> None:
    """Insert missing system options only; never overwrite an administrator's edits."""
    existing = set(db.execute(select(ReferenceData.category, ReferenceData.code)).all())
    for category, options in SYSTEM_OPTIONS.items():
        for i, (code, name_ar, name_en) in enumerate(options):
            if (category, code) not in existing:
                db.add(ReferenceData(category=category, code=code, name_ar=name_ar, name_en=name_en,
                                     sort_order=(i + 1) * 10, is_system=True,
                                     description=SRS_FIXED_EN.get(code) if category == "srs_section" else None))
    db.flush()


def bootstrap(db: Session) -> str | None:
    sync_rbac(db)
    sync_settings(db)
    sync_reference_data(db)
    from app.services.evaluations import sync_criteria
    sync_criteria(db)
    from app.services.kpis import sync_kpis
    sync_kpis(db)
    admin = ensure_initial_admin(db)
    db.commit()
    return admin
