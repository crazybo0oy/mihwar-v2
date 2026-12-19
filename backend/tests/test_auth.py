from datetime import timedelta

from sqlalchemy import select, update

from app.models.base import utcnow
from app.models.identity import User, UserSession
from tests.conftest import ADMIN_PW, NEW_ADMIN_PW

GENERIC = "اسم المستخدم أو كلمة المرور غير صحيحة."


def test_login_sets_secure_cookies_and_returns_profile(client):
    r = client.login("admin", ADMIN_PW)
    body = r.json()
    assert body["username"] == "admin"
    assert "admin" in [x["code"] for x in body["roles"]]
    assert body["must_change_password"] is True
    cookies = r.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith("mihwar_session="))
    assert "HttpOnly" in session_cookie and "SameSite=strict" in session_cookie
    assert any(c.startswith("mihwar_csrf=") and "HttpOnly" not in c for c in cookies)


def test_password_hash_is_argon2id(client, db):
    user = db.scalar(select(User).where(User.username == "admin"))
    assert user.password_hash.startswith("$argon2id$")


def test_session_token_not_stored_in_clear(client, db):
    client.login("admin", ADMIN_PW)
    token = client.cookies.get("mihwar_session")
    sess = db.scalar(select(UserSession))
    assert sess.token_hash != token and token not in sess.token_hash


def test_wrong_password_and_unknown_user_get_same_generic_message(client):
    r1 = client.post("/api/auth/login", json={"username": "admin", "password": "wrong-password-1"})
    r2 = client.post("/api/auth/login", json={"username": "nobody", "password": "wrong-password-1"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["error"]["message"] == r2.json()["error"]["message"] == GENERIC


def test_must_change_password_blocks_other_endpoints(client):
    client.login("admin", ADMIN_PW)
    r = client.get("/api/users")
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "password_change_required"
    r = client.post("/api/auth/change-password", json={"current_password": ADMIN_PW, "new_password": NEW_ADMIN_PW})
    assert r.status_code == 200
    assert client.get("/api/users").status_code == 200


def test_change_password_policy_and_wrong_current(client):
    client.login("admin", ADMIN_PW)
    r = client.post("/api/auth/change-password", json={"current_password": "nope-nope-1", "new_password": NEW_ADMIN_PW})
    assert r.status_code == 400 and r.json()["error"]["code"] == "wrong_password"
    r = client.post("/api/auth/change-password", json={"current_password": ADMIN_PW, "new_password": "short1"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "weak_password"
    r = client.post("/api/auth/change-password", json={"current_password": ADMIN_PW, "new_password": "onlyletterslong"})
    assert r.status_code == 422


def test_lockout_after_repeated_failures_then_admin_unlock(admin, make_user, new_client):
    make_user("target.user", ["viewer"], login=False)
    c = new_client()
    for _ in range(4):
        assert c.post("/api/auth/login", json={"username": "target.user", "password": "bad-pass-123"}).status_code == 401
    r = c.post("/api/auth/login", json={"username": "target.user", "password": "bad-pass-123"})
    assert r.status_code == 429
    # Even the correct password is refused while locked.
    r = c.post("/api/auth/login", json={"username": "target.user", "password": "User-Pass-2026"})
    assert r.status_code == 429
    uid = admin.get("/api/users", params={"search": "target.user"}).json()["items"][0]["id"]
    assert admin.post(f"/api/users/{uid}/unlock").status_code == 200
    c.login("target.user", "User-Pass-2026")


def test_unknown_username_is_also_throttled(client):
    codes = [client.post("/api/auth/login", json={"username": "ghost", "password": "x-123456789"}).status_code
             for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_csrf_required_for_state_changing_requests(admin):
    payload = {"username": "csrf.test", "full_name": "اختبار", "password": "User-Pass-2026", "role_codes": []}
    r = admin.post("/api/users", json=payload, headers={"X-CSRF-Token": ""})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = admin.post("/api/users", json=payload, headers={"X-CSRF-Token": "forged-token"})
    assert r.status_code == 403
    assert admin.post("/api/users", json=payload).status_code == 201


def test_logout_revokes_session(admin):
    assert admin.post("/api/auth/logout").status_code == 200
    assert admin.get("/api/auth/me").status_code == 401


def test_idle_session_expires(admin, db):
    db.execute(update(UserSession).values(last_seen_at=utcnow() - timedelta(minutes=31)))
    db.commit()
    r = admin.get("/api/auth/me")
    assert r.status_code == 401 and r.json()["error"]["code"] == "session_expired"


def test_absolute_session_expiry(admin, db):
    db.execute(update(UserSession).values(expires_at=utcnow() - timedelta(seconds=1)))
    db.commit()
    assert admin.get("/api/auth/me").status_code == 401


def test_password_change_revokes_other_sessions(make_user, new_client):
    c1 = make_user("multi.session", ["viewer"])
    c2 = new_client()
    c2.login("multi.session", "User-Pass-2026")
    r = c1.post("/api/auth/change-password", json={"current_password": "User-Pass-2026", "new_password": "Another-Pass-77"})
    assert r.status_code == 200
    assert c1.get("/api/auth/me").status_code == 200
    assert c2.get("/api/auth/me").status_code == 401


def test_deactivated_user_cannot_login_and_loses_session(admin, make_user):
    c = make_user("to.disable", ["viewer"])
    u = c.user
    r = admin.put(f"/api/users/{u['id']}", json={"full_name": u["full_name"], "is_active": False, "version": u["version"]})
    assert r.status_code == 200, r.text
    assert c.get("/api/auth/me").status_code == 401
    r = c.post("/api/auth/login", json={"username": "to.disable", "password": "User-Pass-2026"})
    assert r.status_code == 401


def test_interface_language_is_saved_per_user(admin, make_user, db):
    me = admin.get("/api/auth/me").json()
    assert me["preferred_language"] == "ar"  # Arabic is the default
    v = admin.get(f"/api/users/{me['id']}").json()["version"]
    r = admin.put("/api/auth/language", json={"language": "en"})
    assert r.status_code == 200 and r.json()["preferred_language"] == "en"
    assert admin.get("/api/auth/me").json()["preferred_language"] == "en"
    # a personal preference does not bump the record version (no conflict for an admin editing this user)
    assert admin.get(f"/api/users/{me['id']}").json()["version"] == v
    assert admin.put("/api/auth/language", json={"language": "fr"}).status_code == 422
    # another user keeps their own language; CSRF is required like any change
    viewer = make_user("lang.viewer", ["viewer"])
    assert viewer.get("/api/auth/me").json()["preferred_language"] == "ar"
    token, viewer.csrf = viewer.csrf, None
    assert viewer.put("/api/auth/language", json={"language": "en"}).status_code == 403
    viewer.csrf = token
    assert viewer.put("/api/auth/language", json={"language": "en"}).status_code == 200
    assert admin.get("/api/auth/me").json()["preferred_language"] == "en"


def test_password_recovery_with_code(admin, make_user, new_client, db):
    from app.models.system import AuditLog
    from app.models.system import SystemSetting
    make_user("forgot.user", ["viewer"], login=False)
    c = new_client()
    body = {"username": "forgot.user", "code": "5151", "new_password": "Recovered-Pass-88"}
    # Not available until the administrator sets a code.
    r = c.post("/api/auth/recover", json=body)
    assert r.status_code == 409 and r.json()["error"]["code"] == "recovery_not_set"
    assert admin.get("/api/auth/recovery-code").json() == {"is_set": False}
    assert admin.put("/api/auth/recovery-code", json={"code": "12"}).status_code == 422
    assert admin.put("/api/auth/recovery-code", json={"code": "5151"}).status_code == 200
    assert admin.get("/api/auth/recovery-code").json() == {"is_set": True}
    row = db.get(SystemSetting, "recovery_code_hash")
    db.refresh(row)
    assert row.value.startswith("$argon2id$") and "5151" not in row.value and not row.is_public
    assert "5151" not in str(c.get("/api/public-settings").json())
    # Wrong code and unknown user get the same message.
    r1 = c.post("/api/auth/recover", json={**body, "code": "0000"})
    r2 = c.post("/api/auth/recover", json={**body, "username": "ghost.user"})
    assert r1.status_code == r2.status_code == 400 and r1.json()["error"]["message"] == r2.json()["error"]["message"]
    # Weak password refused with a valid code.
    assert c.post("/api/auth/recover", json={**body, "new_password": "123"}).status_code == 422
    # Old session ends, new password works, old one does not.
    old = new_client()
    old.login("forgot.user", "User-Pass-2026")
    assert c.post("/api/auth/recover", json=body).status_code == 200
    assert old.get("/api/auth/me").status_code == 401
    assert c.post("/api/auth/login", json={"username": "forgot.user", "password": "User-Pass-2026"}).status_code == 401
    c.login("forgot.user", "Recovered-Pass-88")
    assert db.query(AuditLog).filter(AuditLog.action == "password_recovery").count() >= 3


def test_password_recovery_is_throttled(admin, make_user, new_client):
    make_user("forgot.two", ["viewer"], login=False)
    assert admin.put("/api/auth/recovery-code", json={"code": "5151"}).status_code == 200
    c = new_client()
    codes = [c.post("/api/auth/recover", json={"username": "forgot.two", "code": f"00{i}0", "new_password": "Recovered-Pass-88"}).status_code
             for i in range(6)]
    assert codes[:5] == [400] * 5 and codes[5] == 429
    # Even the right code is refused while paused.
    r = c.post("/api/auth/recover", json={"username": "forgot.two", "code": "5151", "new_password": "Recovered-Pass-88"})
    assert r.status_code == 429
    # Removing the code turns recovery off.
    assert admin.delete("/api/auth/recovery-code").status_code == 200
    assert admin.get("/api/auth/recovery-code").json() == {"is_set": False}


def test_recovery_code_settings_admin_only(make_user):
    v = make_user("viewer.rc", ["viewer"])
    assert v.get("/api/auth/recovery-code").status_code == 403
    assert v.put("/api/auth/recovery-code", json={"code": "5151"}).status_code == 403
