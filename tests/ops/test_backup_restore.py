"""Operations test: backup, data loss, restore, restart persistence – against a real disposable stack.

Run with database/scripts/run_ops_tests.sh (starts project "mihwar-ops" on port 8092 with its own volume
and storage folder, runs the real deployment/linux/backup.sh and restore.sh, then removes everything).
"""
import hashlib
import os
import subprocess
import time

import pytest
import httpx

BASE = os.environ["MIHWAR_OPS_URL"]
ROOT = os.environ["MIHWAR_OPS_ROOT"]
INITIAL_PW = os.environ["MIHWAR_OPS_ADMIN_PASSWORD"]
NEW_PW = "Ops-Root-Pass-2026"
BACKUPS = os.path.join(os.environ["MIHWAR_STORAGE_PATH"], "..", "ops-backups")
PDF = b"%PDF-1.4\n% ops test attachment\n" + os.urandom(64)
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


class Api:
    def __init__(self):
        self.s = httpx.Client(trust_env=False, timeout=60)

    def login(self, pw):
        self.s.cookies.clear()
        r = self.s.post(BASE + "/api/auth/login", json={"username": "admin", "password": pw})
        assert r.status_code == 200, r.text
        self.csrf = self.s.cookies.get("mihwar_csrf")
        return r

    def req(self, method, path, **kw):
        h = kw.pop("headers", {})
        if method != "GET":
            h["X-CSRF-Token"] = self.csrf
        return self.s.request(method, BASE + "/api" + path, headers=h, **kw)


def sh(*args, env=None):
    e = dict(os.environ, **(env or {}))
    r = subprocess.run(args, cwd=ROOT, env=e, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def wait_ready():
    for _ in range(90):
        try:
            if httpx.get(BASE + "/api/health", timeout=3, trust_env=False).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(2)
    raise AssertionError("stack did not become ready")


@pytest.fixture(scope="module")
def api():
    wait_ready()
    a = Api()
    a.login(INITIAL_PW)
    r = a.req("POST", "/auth/change-password", json={"current_password": INITIAL_PW, "new_password": NEW_PW})
    assert r.status_code == 200, r.text
    a.login(NEW_PW)
    return a


def scenario_names(api):
    return sorted(x["name_ar"] for x in api.req("GET", "/scenarios", params={"page_size": 100}).json()["items"])


def test_backup_then_restore_recovers_database_and_files(api):
    s1 = api.req("POST", "/scenarios", json={"origin": "inventory", "name_ar": "سيناريو قبل النسخ"}).json()
    up = api.req("POST", f"/scenarios/{s1['id']}/attachments", files={"file": ("doc.pdf", PDF, "application/pdf")})
    assert up.status_code == 201, up.text
    att = up.json()["id"]
    assert api.req("POST", "/settings/logo", files={"file": ("l.png", PNG, "image/png")}).status_code == 200
    before = scenario_names(api)

    out = sh("sh", "deployment/linux/backup.sh", BACKUPS)
    assert "[OK] Backup complete" in out
    folders = sorted(d for d in os.listdir(BACKUPS) if d.startswith("mihwar-"))
    src = os.path.join(BACKUPS, folders[-1])
    assert {"database.dump", "storage.tar.gz", "SHA256SUMS", "backup-info.txt"} <= set(os.listdir(src))
    head = max(f[:4] for f in os.listdir(os.path.join(ROOT, "backend", "migrations", "versions")) if f[:4].isdigit())
    assert f"schema_revision={head}" in open(os.path.join(src, "backup-info.txt")).read()

    # simulate loss: new data, archived scenario, deleted file, removed logo
    api.req("POST", "/scenarios", json={"origin": "inventory", "name_ar": "سيناريو بعد النسخ"})
    ver = api.req("GET", f"/scenarios/{s1['id']}").json()["basic"]["version"]
    assert api.req("POST", f"/scenarios/{s1['id']}/archive", json={"version": ver}).status_code == 200
    for root, _, files in os.walk(os.path.join(os.environ["MIHWAR_STORAGE_PATH"], "uploads")):
        for f in files:
            os.remove(os.path.join(root, f))
    api.req("DELETE", "/settings/logo")

    out = sh("sh", "deployment/linux/restore.sh", src, "--yes")
    assert "[OK] Restore complete" in out
    wait_ready()
    api.login(NEW_PW)  # sessions in the restored database are the old ones; log in again
    assert scenario_names(api) == before
    card = api.req("GET", f"/scenarios/{s1['id']}").json()
    assert card["basic"]["archived_at"] is None
    got = api.req("GET", f"/attachments/{att}/download")
    assert got.status_code == 200 and hashlib.sha256(got.content).digest() == hashlib.sha256(PDF).digest()
    assert api.req("GET", "/ui-config").json()["has_logo"] is True
    # the safety backup of the state before the restore exists too
    assert any(d.startswith("mihwar-") for d in os.listdir(os.path.join(ROOT, "backups", "before-restore")))


def test_corrupted_backup_is_refused(api):
    folders = sorted(d for d in os.listdir(BACKUPS) if d.startswith("mihwar-"))
    src = os.path.join(BACKUPS, folders[-1])
    with open(os.path.join(src, "storage.tar.gz"), "ab") as fh:
        fh.write(b"tampered")
    r = subprocess.run(["sh", "deployment/linux/restore.sh", src, "--yes"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode != 0 and "Checksum mismatch" in (r.stdout + r.stderr)


def test_data_survives_full_restart(api):
    before = scenario_names(api)
    sh("docker", "compose", "down")  # containers removed, volume kept
    sh("docker", "compose", "up", "-d", "--no-build")
    wait_ready()
    api.login(NEW_PW)
    assert scenario_names(api) == before


def test_automatic_backup_service_script(api, tmp_path):
    """Runs deployment/linux/backup-loop.sh (the production backup service) once, in the same image."""
    out_dir = tmp_path / "auto"
    out_dir.mkdir()
    env_file = open(os.path.join(ROOT, ".env")).read()
    val = dict(line.split("=", 1) for line in env_file.splitlines() if "=" in line and not line.startswith("#"))
    sh("docker", "run", "--rm", "--network", "mihwar-ops_internal",
       "-e", "PGHOST=db", "-e", f"PGUSER={val.get('POSTGRES_USER', 'mihwar')}", "-e", f"PGPASSWORD={val['POSTGRES_PASSWORD']}",
       "-e", f"PGDATABASE={val.get('POSTGRES_DB', 'mihwar')}", "-e", "BACKUP_HOUR_UTC=22", "-e", "BACKUP_KEEP=3",
       "-v", f"{ROOT}/deployment/linux/backup-loop.sh:/backup-loop.sh:ro",
       "-v", f"{os.environ['MIHWAR_STORAGE_PATH']}:/storage:ro", "-v", f"{out_dir}:/backups",
       "postgres:16-alpine", "sh", "/backup-loop.sh", "--once")
    made = [d for d in os.listdir(out_dir) if d.startswith("mihwar-")]
    assert len(made) == 1 and not made[0].endswith(".failed")
    files = set(os.listdir(out_dir / made[0]))
    assert {"database.dump", "storage.tar.gz", "SHA256SUMS", "backup-info.txt"} <= files
    assert "source=automatic" in (out_dir / made[0] / "backup-info.txt").read_text()


def test_production_configuration_is_valid(tmp_path):
    """The production compose file resolves, and nginx accepts the HTTPS configuration."""
    env = {"MIHWAR_DOMAIN": "mihwar.example.org", "MIHWAR_CERT_DIR": str(tmp_path)}
    cfg = sh("docker", "compose", "-f", "docker-compose.yml", "-f", "docker-compose.prod.yml", "config", env=env)
    assert "MIHWAR_ENVIRONMENT: production" in cfg and 'MIHWAR_COOKIE_SECURE: "true"' in cfg
    assert "published: \"443\"" in cfg
    assert "published: \"5432\"" not in cfg  # the database is never exposed
    subprocess.run(["openssl", "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1", "-subj", "/CN=test",
                    "-keyout", str(tmp_path / "privkey.pem"), "-out", str(tmp_path / "fullchain.pem")],
                   check=True, capture_output=True)
    os.chmod(tmp_path / "privkey.pem", 0o644)
    sh("docker", "run", "--rm",
       "-v", f"{ROOT}/deployment/nginx/production.conf:/etc/nginx/conf.d/default.conf:ro",
       "-v", f"{ROOT}/deployment/nginx/mihwar-locations.conf:/etc/nginx/mihwar/mihwar-locations.conf:ro",
       "-v", f"{ROOT}/deployment/nginx/security-headers.conf:/etc/nginx/mihwar/security-headers.conf:ro",
       "-v", f"{tmp_path}:/etc/nginx/certs:ro", "--add-host", "backend:127.0.0.1",
       "nginx:1.28-alpine", "nginx", "-t")


def test_database_port_not_published():
    cid = sh("docker", "compose", "ps", "-q", "db").strip()
    bindings = sh("docker", "inspect", "-f", "{{json .HostConfig.PortBindings}}", cid).strip()
    assert bindings in ("{}", "null")
    web = sh("docker", "compose", "ps", "-q", "web").strip()
    assert "127.0.0.1" in sh("docker", "inspect", "-f", "{{json .HostConfig.PortBindings}}", web)  # local: loopback only
