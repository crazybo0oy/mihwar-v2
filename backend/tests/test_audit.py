import json

from sqlalchemy import select

from app.models.system import AuditLog
from tests.conftest import ADMIN_PW


def test_core_actions_are_audited_without_secrets(admin, client, db):
    client.post("/api/auth/login", json={"username": "admin", "password": "wrong-pass-123"})
    r = admin.post("/api/users", json={"username": "audited.user", "full_name": "مستخدم مدقق",
                                       "password": "Secret-Pass-2026", "role_codes": ["viewer"]})
    u = r.json()
    admin.put(f"/api/users/{u['id']}", json={"full_name": "اسم جديد", "is_active": True, "version": u["version"]})
    admin.post(f"/api/users/{u['id']}/reset-password", json={"new_password": "Other-Secret-2026"})

    actions = [a.action for a in db.scalars(select(AuditLog).order_by(AuditLog.occurred_at))]
    for expected in ("login", "login_failed", "password_change", "create", "update", "password_reset"):
        assert expected in actions, expected

    dump = json.dumps([(a.changes, a.note) for a in db.scalars(select(AuditLog))], ensure_ascii=False)
    for secret in ("Secret-Pass-2026", "Other-Secret-2026", ADMIN_PW, "wrong-pass-123", "$argon2"):
        assert secret not in dump

    upd = db.scalar(select(AuditLog).where(AuditLog.action == "update"))
    assert json.loads(upd.changes)["full_name"] == {"from": "مستخدم مدقق", "to": "اسم جديد"}
    assert upd.username == "admin" and upd.entity_id == u["id"]


def test_audit_api_filters_and_pagination(admin):
    for i in range(3):
        admin.post("/api/users", json={"username": f"aud.{i}", "full_name": "مستخدم", "password": "User-Pass-2026"})
    r = admin.get("/api/audit-logs", params={"action": "create", "username": "admin", "page_size": 2}).json()
    assert r["total"] == 3 and len(r["items"]) == 2
    assert "create" in admin.get("/api/audit-logs/actions").json()
    failed = admin.get("/api/audit-logs", params={"succeeded": False}).json()
    assert all(not x["succeeded"] for x in failed["items"])
