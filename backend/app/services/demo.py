"""Demo data (clearly flagged with is_demo) – separate from real data.

Phase 1: demo organization units and one test account per role.
Phase 2: 20 demo scenarios with demo reference items, usage and impact records.
"""
import secrets
import string

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.identity import Role, User, UserRole, UserSession
from app.models.organization import Department
from app.models.system import Notification
from app.security.passwords import hash_password, password_policy_errors
from app.services import audit
from app.services.demo_scenarios import (
    remove_demo_assignments, remove_demo_evaluations, remove_demo_scenarios, seed_demo_assignments,
    seed_demo_evaluations, seed_demo_scenarios,
)

DEMO_DEPARTMENTS = [
    ("DEMO-SEC-1", "القطاع التجريبي الأول", "sector", None),
    ("DEMO-DEP-1", "الإدارة التجريبية للتدريب", "department", "DEMO-SEC-1"),
    ("DEMO-SEC-TR", "القسم التجريبي للسيناريوهات", "section", "DEMO-DEP-1"),
]

DEMO_USERS = [
    ("demo.admin", "حساب تجريبي – مدير النظام", "admin"),
    ("demo.head", "حساب تجريبي – رئيس القسم", "section_head"),
    ("demo.programmer", "حساب تجريبي – مبرمج", "programmer"),
    ("demo.employee", "حساب تجريبي – موظف", "employee"),
    ("demo.reviewer", "حساب تجريبي – مراجع", "reviewer"),
    ("demo.viewer", "حساب تجريبي – مستخدم اطلاع", "viewer"),
]


def generate_password(length: int = 14) -> str:
    alphabet = string.ascii_letters + string.digits
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if any(c.isdigit() for c in pw) and any(c.isalpha() for c in pw):
            return pw


def seed_demo(db: Session, password: str | None = None) -> tuple[list[str], str]:
    password = password or generate_password()
    for uname, *_ in DEMO_USERS:
        errors = password_policy_errors(password, uname)
        if errors:
            raise SystemExit(" ".join(errors))
    deps: dict[str, Department] = {d.code: d for d in db.scalars(select(Department).where(Department.code.like("DEMO-%")))}
    for code, name, level, parent in DEMO_DEPARTMENTS:
        d = deps.get(code)
        if d is None:
            d = Department(code=code, name_ar=name, level_code=level, is_demo=True,
                           parent_id=deps[parent].id if parent else None)
            db.add(d)
            db.flush()
            deps[code] = d
        else:
            d.archived_at, d.archived_by, d.is_active = None, None, True
    section = deps["DEMO-SEC-TR"]
    roles = {r.code: r for r in db.scalars(select(Role))}
    created = []
    for uname, full_name, role_code in DEMO_USERS:
        u = db.scalar(select(User).where(User.username == uname))
        if u is not None and not u.is_demo:
            raise SystemExit(f"Username {uname} belongs to a real (non-demo) account; aborting.")
        if u is None:
            u = User(username=uname, full_name=full_name, is_demo=True, department_id=section.id,
                     password_hash=hash_password(password), must_change_password=False, job_title="حساب اختبار")
            db.add(u)
            db.flush()
        else:
            u.password_hash = hash_password(password)
            u.archived_at, u.archived_by, u.is_active = None, None, True
            u.failed_login_count, u.locked_until = 0, None
        db.execute(delete(UserRole).where(UserRole.user_id == u.id))
        db.add(UserRole(user_id=u.id, role_id=roles[role_code].id))
        created.append(uname)
    scenarios = seed_demo_scenarios(db)
    demo_users = {u.username: u for u in db.scalars(select(User).where(User.username.in_(created)))}
    assignments = seed_demo_assignments(db, demo_users)
    evals = seed_demo_evaluations(db, demo_users)
    audit.record(db, "demo_seed", username="system",
                 note=f"demo accounts: {len(created)}, scenarios: {scenarios}, assignments: {assignments}, "
                      f"evaluations: {evals['evaluations']}, opportunities: {evals['opportunities']}")
    db.commit()
    return created, password


def remove_demo(db: Session) -> dict:
    """Logically remove demo records (archive + deactivate). Real data is never touched.

    Demo rows are archived rather than physically deleted because audit log entries
    reference them and the audit trail must stay intact.
    """
    now = utcnow()
    users = list(db.scalars(select(User).where(User.is_demo.is_(True), User.archived_at.is_(None))))
    for u in users:
        u.is_active = False
        u.archived_at = now
        db.execute(delete(UserSession).where(UserSession.user_id == u.id))
        db.execute(delete(Notification).where(Notification.user_id == u.id))
    deps = list(db.scalars(select(Department).where(Department.is_demo.is_(True), Department.archived_at.is_(None))))
    for d in deps:
        d.is_active = False
        d.archived_at = now
    extra = remove_demo_scenarios(db)
    extra["assignments"] = remove_demo_assignments(db)
    extra.update(remove_demo_evaluations(db))
    audit.record(db, "demo_remove", username="system",
                 note=f"users={len(users)} departments={len(deps)} scenarios={extra['scenarios']}")
    db.commit()
    return {"users": len(users), "departments": len(deps), **extra}
