import pytest

PROTECTED_GET = ["/api/users", "/api/roles", "/api/permissions", "/api/audit-logs", "/api/system/status",
                 "/api/notifications", "/api/departments", "/api/auth/me"]


@pytest.mark.parametrize("path", PROTECTED_GET)
def test_unauthenticated_requests_are_rejected(client, path):
    assert client.get(path).status_code == 401


def test_public_endpoints(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    s = client.get("/api/public-settings").json()
    assert s["system_name_ar"] == "محور" and "reference_prefix" not in s


def test_viewer_is_read_only(make_user):
    v = make_user("viewer.one", ["viewer"])
    assert v.get("/api/system/status").status_code == 200
    assert v.get("/api/users").status_code == 403
    assert v.get("/api/audit-logs").status_code == 403
    assert v.post("/api/users", json={"username": "x.y.z", "full_name": "س", "password": "User-Pass-2026"}).status_code == 403
    perms = set(v.get("/api/auth/me").json()["permissions"])
    assert perms == {"dashboard.view", "scenarios.view_all", "reports.view", "kpis.view", "documents.view"}


def test_section_head_can_view_but_not_manage_users(make_user):
    h = make_user("head.one", ["section_head"])
    assert h.get("/api/users").status_code == 200
    assert h.post("/api/users", json={"username": "x.y.z", "full_name": "سس", "password": "User-Pass-2026"}).status_code == 403
    assert h.get("/api/audit-logs").status_code == 403


@pytest.mark.parametrize("role", ["programmer", "employee", "reviewer"])
def test_operational_roles_cannot_reach_admin_functions(make_user, role):
    c = make_user(f"{role}.one", [role])
    for path in ("/api/users", "/api/audit-logs", "/api/roles"):
        assert c.get(path).status_code == 403, path
    assert c.put("/api/roles/viewer/permissions", json={"permissions": [], "version": 1}).status_code == 403


def test_role_permission_changes_apply_server_side(admin, make_user):
    roles = {r["code"]: r for r in admin.get("/api/roles").json()}
    assert len(roles) == 6 and roles["admin"]["editable"] is False
    v = make_user("viewer.two", ["viewer"])
    assert v.get("/api/audit-logs").status_code == 403
    viewer = roles["viewer"]
    r = admin.put("/api/roles/viewer/permissions",
                  json={"permissions": viewer["permissions"] + ["audit.view"], "version": viewer["version"]})
    assert r.status_code == 200, r.text
    assert v.get("/api/audit-logs").status_code == 200  # effective immediately, no re-login
    # stale version is rejected
    r = admin.put("/api/roles/viewer/permissions", json={"permissions": [], "version": viewer["version"]})
    assert r.status_code == 409
    logs = admin.get("/api/audit-logs", params={"action": "permission_change"}).json()["items"]
    assert logs and "audit.view" in logs[0]["changes"]


def test_admin_role_permissions_are_locked(admin):
    r = admin.put("/api/roles/admin/permissions", json={"permissions": [], "version": 1})
    assert r.status_code == 422


def test_unknown_permission_rejected(admin):
    role = {r["code"]: r for r in admin.get("/api/roles").json()}["viewer"]
    r = admin.put("/api/roles/viewer/permissions", json={"permissions": ["nope.nope"], "version": role["version"]})
    assert r.status_code == 422


def test_notifications_are_private(make_user):
    a = make_user("notif.a", ["viewer"])
    b = make_user("notif.b", ["viewer"])
    items = a.get("/api/notifications").json()["items"]
    assert items and items[0]["type_code"] == "account_created"
    assert b.post(f"/api/notifications/{items[0]['id']}/read").status_code == 404
    assert a.post(f"/api/notifications/{items[0]['id']}/read").status_code == 200
    assert a.get("/api/notifications").json()["unread_count"] == 0
