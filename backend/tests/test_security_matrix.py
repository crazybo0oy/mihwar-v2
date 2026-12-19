"""Phase 6: server-side protection across EVERY API route (not just hidden buttons).

The route list is read from the application itself, so a route added later is covered automatically.
"""
import re
import uuid

import pytest
from app.main import app

# routes that are meant to be reachable without a session (login page needs them)
PUBLIC = {
    ("GET", "/api/health"), ("POST", "/api/auth/login"), ("GET", "/api/public-settings"),
    ("POST", "/api/auth/recover"),  # 2.1.0 forgot password: recovery code, throttled (tests/test_auth.py)
    ("GET", "/api/ui-config"), ("GET", "/api/branding/logo"),
}
# routes every signed-in user may call for their own account (no special permission)
OWN_ACCOUNT = {
    ("POST", "/api/auth/logout"), ("GET", "/api/auth/me"), ("POST", "/api/auth/change-password"),
    ("PUT", "/api/auth/language"),
}


def _routes():
    out = []
    for path, ops in app.openapi()["paths"].items():
        for m in ops:
            if m.upper() not in ("HEAD", "OPTIONS"):
                out.append((m.upper(), path))
    return sorted(out)


def _fill(path: str) -> str:
    return re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)


ROUTES = _routes()


def test_route_inventory_is_large():
    assert len(ROUTES) > 100  # sanity: the matrix really covers the whole API


@pytest.mark.parametrize("method,path", [r for r in ROUTES if r not in PUBLIC])
def test_every_private_route_needs_a_session(client, method, path):
    r = client.request(method, _fill(path), json={})
    assert r.status_code == 401, (method, path, r.status_code)


def test_public_routes_answer_without_session(client):
    for method, path in sorted(PUBLIC):
        if method == "GET":
            assert client.get(path).status_code in (200, 404), path  # 404 = no logo uploaded


def test_writes_need_the_csrf_token(admin):
    token, admin.csrf = admin.csrf, None
    try:
        for method, path in ROUTES:
            if method != "GET" and (method, path) not in PUBLIC:
                r = admin.request(method, _fill(path), json={})
                assert r.status_code == 403, (method, path, r.status_code)
    finally:
        admin.csrf = token


# POST only because the body is large (chart images); it changes nothing and needs reports.view (2.1.0)
READ_ONLY_POSTS = {("POST", "/api/performance/export"), ("POST", "/api/missing-sheet"), ("POST", "/api/missing-sheet/export")}


def test_viewer_cannot_change_anything(make_user):
    viewer = make_user("viewer6", ["viewer"])
    allowed = []
    # Routes on one scenario check the user's rights on THAT scenario after loading it, so with a
    # random id they answer 404/422. They are covered with a real scenario in the next test.
    scoped = ("/api/scenarios/{scenario_id}/", "/api/attachments/{attachment_id}/")
    for method, path in ROUTES:
        if method == "GET" or (method, path) in PUBLIC | OWN_ACCOUNT | READ_ONLY_POSTS or path.startswith("/api/notifications"):
            continue
        r = viewer.request(method, _fill(path), json={})
        if path.startswith(scoped) and r.status_code in (404, 422):
            continue
        # 403 = refused by permission; 404/422 would mean the permission check came AFTER lookup/validation
        if r.status_code != 403:
            allowed.append((method, path, r.status_code))
    assert allowed == [], "\n".join(map(str, allowed))


ADMIN_ONLY_READS = ["/api/users", "/api/roles", "/api/audit-logs", "/api/settings/ui", "/api/data/export",
                    "/api/data/import/template"]


def test_viewer_cannot_read_administration(make_user):
    viewer = make_user("viewer7", ["viewer"])
    for path in ADMIN_ONLY_READS:
        assert viewer.get(path).status_code == 403, path


SECTIONS = ["basic", "technical", "training", "design", "usage", "results", "administrative"]


def test_viewer_cannot_change_a_real_scenario(admin, make_user):
    s = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو لاختبار الصلاحيات"}).json()
    sid = s["id"]
    card = admin.get(f"/api/scenarios/{sid}").json()
    viewer = make_user("viewer8", ["viewer"])
    assert viewer.get(f"/api/scenarios/{sid}").status_code == 200  # can read
    v = card["basic"]["version"]
    attempts = [("PUT", f"/api/scenarios/{sid}/basic", {"name_ar": "تعديل غير مصرح", "version": v})]
    for sec in SECTIONS[1:]:
        attempts.append(("PUT", f"/api/scenarios/{sid}/{sec}", {"version": card["sections"][sec]["version"]}))
    attempts += [
        ("POST", f"/api/scenarios/{sid}/usage-records", {"record_type": "monthly", "period_start": "2026-01-01",
                                                          "period_end": "2026-01-31", "sessions_count": 1}),
        ("POST", f"/api/scenarios/{sid}/impact-records", {"record_kind": "impact", "impact_area": "operational",
                                                           "description": "أثر", "evidence": "دليل"}),
        ("POST", f"/api/scenarios/{sid}/workflow", {"action": "submit", "version": v}),
        ("POST", f"/api/scenarios/{sid}/workflow", {"action": "approve", "version": v}),
        ("POST", f"/api/scenarios/{sid}/comments", {"comment": "ملاحظة غير مصرح بها"}),
        ("POST", f"/api/scenarios/{sid}/archive", {"version": v}),
    ]
    for method, path, body in attempts:
        r = viewer.request(method, path, json=body)
        assert r.status_code == 403, (method, path, r.status_code, r.text)
    after = admin.get(f"/api/scenarios/{sid}").json()
    assert after["basic"]["name_ar"] == "سيناريو لاختبار الصلاحيات" and after["basic"]["version"] == v
