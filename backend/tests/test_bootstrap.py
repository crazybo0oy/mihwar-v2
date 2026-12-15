from sqlalchemy import func, select

from app.models.identity import Permission, Role, User
from app.security.catalog import PERMISSIONS, ROLES
from app.services.bootstrap import bootstrap
from app.services.demo import remove_demo, seed_demo


def test_bootstrap_is_idempotent(db):
    bootstrap(db)
    bootstrap(db)
    assert db.scalar(select(func.count()).select_from(Permission)) == len(PERMISSIONS)
    assert db.scalar(select(func.count()).select_from(Role)) == len(ROLES)
    assert db.scalar(select(func.count()).select_from(User)) == 1  # only the initial admin


def test_demo_seed_and_remove_never_touch_real_users(db, admin):
    admin.post("/api/users", json={"username": "real.person", "full_name": "مستخدم فعلي", "password": "User-Pass-2026"})
    users, pw = seed_demo(db)
    assert len(users) == 6 and len(pw) >= 10
    assert db.scalar(select(func.count()).select_from(User).where(User.is_demo.is_(True))) == 6
    result = remove_demo(db)
    assert result["users"] == 6
    db.expire_all()
    real = db.scalar(select(User).where(User.username == "real.person"))
    assert real.archived_at is None and real.is_active
    assert db.scalar(select(func.count()).select_from(User).where(
        User.is_demo.is_(True), User.archived_at.is_(None))) == 0
