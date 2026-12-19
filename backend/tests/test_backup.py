"""2.1.0: full backup download and restore from Settings (administrator only)."""
import io
import json
import zipfile
from pathlib import Path

from app.core.config import get_settings
from tests.conftest import NEW_ADMIN_PW


def _scenario(c, name):
    r = c.post("/api/scenarios", json={"origin": "inventory", "name_ar": name})
    assert r.status_code == 201, r.text
    return r.json()


def _names(c):
    return sorted(s["name_ar"] for s in c.get("/api/scenarios", params={"page_size": 100}).json()["items"])


def test_backup_and_restore_moves_everything(admin, new_client):
    _scenario(admin, "سيناريو في النسخة")
    upload_dir = Path(get_settings().storage_dir) / "uploads" / "2026" / "12"
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / "keep.txt").write_bytes(b"attachment-bytes")

    r = admin.get("/api/data/backup")
    assert r.status_code == 200, r.text
    assert "mihwar-backup-" in r.headers["content-disposition"]
    backup = r.content
    z = zipfile.ZipFile(io.BytesIO(backup))
    manifest = json.loads(z.read("manifest.json"))
    assert manifest["kind"] == "backup" and "user_sessions" not in manifest["load_order"]
    assert "argon2" in z.read("data/users.csv").decode("utf-8-sig")  # sign-ins survive the move
    assert z.read("files/uploads/2026/12/keep.txt") == b"attachment-bytes"

    # Data changes after the backup, and the file disappears.
    _scenario(admin, "سيناريو بعد النسخة")
    (upload_dir / "keep.txt").unlink()

    r = admin.post("/api/data/backup/restore", files={"file": ("b.zip", backup, "application/zip")})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["files"] >= 1 and out["safety_copy"].startswith("mihwar-before-restore-")
    assert (upload_dir / "keep.txt").read_bytes() == b"attachment-bytes"
    safety = Path(get_settings().storage_dir) / "safety-backups" / out["safety_copy"]
    assert safety.is_file()

    # The old session is gone; the same password still works and the data is the backup's.
    assert admin.get("/api/scenarios").status_code == 401
    c = new_client()
    c.login("admin", NEW_ADMIN_PW)
    assert _names(c) == ["سيناريو في النسخة"]
    r = c.get("/api/audit-logs", params={"action": "restore"})
    assert r.status_code == 200, r.text
    log = r.json()["items"]
    assert log and log[0]["entity_type"] == "full_backup"


def test_restore_rejects_wrong_files_and_changes_nothing(admin):
    _scenario(admin, "يبقى كما هو")
    bad = admin.post("/api/data/backup/restore", files={"file": ("x.zip", b"not a zip", "application/zip")})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "backup_invalid"

    export = admin.get("/api/data/export").content  # migration export is not a backup
    r = admin.post("/api/data/backup/restore", files={"file": ("e.zip", export, "application/zip")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "backup_invalid"

    backup = admin.get("/api/data/backup").content
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(backup)) as src, zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            data = src.read(info)
            if info.filename == "manifest.json":
                m = json.loads(data)
                m["schema_revision"] = "0001_old"
                data = json.dumps(m).encode()
            dst.writestr(info, data)
    r = admin.post("/api/data/backup/restore", files={"file": ("old.zip", buf.getvalue(), "application/zip")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "backup_version"
    assert _names(admin) == ["يبقى كما هو"]


def test_data_status_and_inspect_compare_before_import(admin, make_user):
    """2.1.0: readings to know which PC has the newer data; the import comparison changes nothing."""
    _scenario(admin, "سيناريو قبل النسخة")
    st = admin.get("/api/data/status").json()
    assert st["last_entry"]["at"] and st["db_bytes"] and st["schema_revision"]
    assert next(c for c in st["counts"] if c["table"] == "scenarios")["count"] >= 1
    backup = admin.get("/api/data/backup").content
    with zipfile.ZipFile(io.BytesIO(backup)) as z:
        assert json.loads(z.read("summary.json"))["last_entry"]["at"] == st["last_entry"]["at"]
    assert admin.get("/api/data/status").json()["last_backup_at"]
    r = admin.post("/api/data/backup/inspect", files={"file": ("b.zip", backup, "application/zip")})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["compatible"] and d["newer"] == "same"
    # a new entry after the backup makes this PC the newer one
    _scenario(admin, "سيناريو بعد النسخة")
    d = admin.post("/api/data/backup/inspect", files={"file": ("b.zip", backup, "application/zip")}).json()
    assert d["newer"] == "current"
    before = next(c for c in d["backup"]["counts"] if c["table"] == "scenarios")["count"]
    now = next(c for c in d["current"]["counts"] if c["table"] == "scenarios")["count"]
    assert now == before + 1
    assert "سيناريو بعد النسخة" in _names(admin)  # inspecting changed nothing
    bad = admin.post("/api/data/backup/inspect", files={"file": ("x.zip", b"nope", "application/zip")})
    assert bad.status_code in (400, 422)
    head = make_user("statushead", ["section_head"])
    assert head.get("/api/data/status").status_code == 403
    assert head.post("/api/data/backup/inspect", files={"file": ("b.zip", backup, "application/zip")}).status_code == 403


def test_backup_is_administrator_only(make_user):
    head = make_user("head-bk", ["section_head"])
    assert head.get("/api/data/backup").status_code == 403
    r = head.post("/api/data/backup/restore", files={"file": ("b.zip", b"x", "application/zip")})
    assert r.status_code == 403


def test_restart_button_admin_only_and_native_only(admin, make_user):
    # 2.1.0: the in-app "update system" button works only on native Windows; this test server is Linux.
    assert admin.get("/api/system/restart").json() == {"available": False}
    r = admin.post("/api/system/restart")
    assert r.status_code == 409 and r.json()["error"]["code"] == "restart_unavailable"
    viewer = make_user("viewer.restart", ["viewer"])
    assert viewer.post("/api/system/restart").status_code == 403
