from sqlalchemy import select

from app.core.database import get_engine, get_session_factory
from app.models.identity import User


def _create(admin, username="new.user", **kw):
    payload = {"username": username, "full_name": "مستخدم جديد", "password": "User-Pass-2026",
               "role_codes": ["employee"], **kw}
    return admin.post("/api/users", json=payload)


def test_create_and_get_user(admin):
    r = _create(admin, email="user@example.org", job_title="محلل")
    assert r.status_code == 201, r.text
    u = r.json()
    assert u["username"] == "new.user" and u["roles"][0]["code"] == "employee" and u["version"] == 1
    assert "password_hash" not in r.text and "User-Pass-2026" not in r.text and "argon2" not in r.text
    assert admin.get(f"/api/users/{u['id']}").json()["email"] == "user@example.org"


def test_username_is_normalised_and_unique(admin):
    assert _create(admin, username="Mixed.Case").json()["username"] == "mixed.case"
    r = _create(admin, username="mixed.case")
    assert r.status_code == 409 and r.json()["error"]["code"] == "duplicate_username"


def test_validation_errors(admin):
    assert _create(admin, username="ab").status_code == 422
    assert _create(admin, username="bad name").status_code == 422
    assert _create(admin, password="weak").status_code == 422
    assert _create(admin, email="not-an-email").status_code == 422
    assert _create(admin, role_codes=["ghost"]).status_code == 422


def test_search_filter_and_pagination(admin):
    for i in range(25):
        assert _create(admin, username=f"bulk.{i:02d}", full_name=f"موظف رقم {i}").status_code == 201
    page1 = admin.get("/api/users", params={"search": "bulk", "page_size": 10}).json()
    assert page1["total"] == 25 and len(page1["items"]) == 10
    page3 = admin.get("/api/users", params={"search": "bulk", "page_size": 10, "page": 3}).json()
    assert len(page3["items"]) == 5
    arabic = admin.get("/api/users", params={"search": "رقم 7"}).json()
    assert arabic["total"] == 1
    by_role = admin.get("/api/users", params={"role": "admin"}).json()
    assert [u["username"] for u in by_role["items"]] == ["admin"]


def test_update_with_optimistic_locking(admin):
    u = _create(admin).json()
    body = {"full_name": "اسم معدل", "is_active": True, "version": u["version"], "role_codes": ["employee", "reviewer"]}
    r = admin.put(f"/api/users/{u['id']}", json=body)
    assert r.status_code == 200, r.text
    updated = r.json()
    assert updated["full_name"] == "اسم معدل" and updated["version"] == u["version"] + 1
    assert {x["code"] for x in updated["roles"]} == {"employee", "reviewer"}
    # A second editor holding the old version gets a conflict instead of overwriting.
    r = admin.put(f"/api/users/{u['id']}", json={**body, "full_name": "تعديل متزامن"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "version_conflict"


def test_role_only_change_bumps_version(admin):
    u = _create(admin).json()
    r = admin.put(f"/api/users/{u['id']}", json={"full_name": u["full_name"], "is_active": True,
                                                 "version": u["version"], "role_codes": ["viewer"]})
    assert r.json()["version"] == u["version"] + 1


def test_archive_and_restore(admin, new_client):
    u = _create(admin).json()
    r = admin.post(f"/api/users/{u['id']}/archive", json={"version": u["version"]})
    assert r.status_code == 200 and r.json()["archived_at"]
    assert admin.get("/api/users", params={"search": "new.user"}).json()["total"] == 0
    assert admin.get("/api/users", params={"search": "new.user", "status": "archived"}).json()["total"] == 1
    c = new_client()
    assert c.post("/api/auth/login", json={"username": "new.user", "password": "User-Pass-2026"}).status_code == 401
    r = admin.post(f"/api/users/{u['id']}/restore", json={"version": r.json()["version"]})
    assert r.status_code == 200 and r.json()["archived_at"] is None
    c.login("new.user", "User-Pass-2026")


def test_cannot_archive_or_disable_self_or_last_admin(admin):
    me = admin.get("/api/auth/me").json()
    u = admin.get(f"/api/users/{me['id']}").json()
    assert admin.post(f"/api/users/{me['id']}/archive", json={"version": u["version"]}).status_code == 422
    r = admin.put(f"/api/users/{me['id']}", json={"full_name": u["full_name"], "is_active": False, "version": u["version"]})
    assert r.status_code == 422
    r = admin.put(f"/api/users/{me['id']}", json={"full_name": u["full_name"], "is_active": True,
                                                  "version": u["version"], "role_codes": ["viewer"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "last_admin"


def test_admin_reset_password_forces_change_and_ends_sessions(admin, make_user):
    c = make_user("reset.me", ["viewer"])
    r = admin.post(f"/api/users/{c.user['id']}/reset-password", json={"new_password": "Temp-Pass-2026"})
    assert r.status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    c.login("reset.me", "Temp-Pass-2026")
    assert c.get("/api/system/status").status_code == 403  # must change first


def test_data_persists_across_engine_restart(admin):
    _create(admin, username="persist.me")
    get_engine().dispose()  # drop every pooled connection, as a process restart would
    db = get_session_factory()()
    try:
        assert db.scalar(select(User).where(User.username == "persist.me")) is not None
    finally:
        db.close()


def test_user_specific_permissions(admin, make_user):
    """2.1.0: the administrator picks the screens and actions of one user (a personal role)."""
    emp = make_user("custom.perm", ["employee"])
    u = admin.get(f"/api/users/{emp.user['id']}").json()
    r = admin.put(f"/api/users/{u['id']}/permissions",
                  json={"permissions": ["dashboard.view", "reports.view"], "version": u["version"]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert [x["code"] for x in out["roles"]] == ["u-" + u["id"].replace("-", "")[:12]]
    me = emp.get("/api/auth/me").json()
    assert sorted(me["permissions"]) == ["dashboard.view", "reports.view"]
    assert emp.get("/api/users").status_code == 403
    # stale version, unknown code, administrator, non-admin caller
    assert admin.put(f"/api/users/{u['id']}/permissions", json={"permissions": [], "version": u["version"]}).status_code == 409
    assert admin.put(f"/api/users/{u['id']}/permissions",
                     json={"permissions": ["nope"], "version": out["version"]}).status_code == 422
    me_admin = admin.get("/api/auth/me").json()
    a = admin.get(f"/api/users/{me_admin['id']}").json()
    assert admin.put(f"/api/users/{a['id']}/permissions", json={"permissions": [], "version": a["version"]}).status_code == 422
    assert emp.put(f"/api/users/{u['id']}/permissions", json={"permissions": [], "version": out["version"]}).status_code == 403
    acts = [x["action"] for x in admin.get("/api/audit-logs", params={"entity_type": "user"}).json()["items"]]
    assert "permission_change" in acts
