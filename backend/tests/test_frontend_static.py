"""Windows native mode: the backend serves the frontend with the same protections as Nginx."""
import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.router import api_router
from app.web import SECURITY_HEADERS, mount_frontend

FRONTEND = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "frontend")


def _client():
    app = FastAPI()
    app.include_router(api_router)
    mount_frontend(app, FRONTEND)
    return TestClient(app)


def test_root_redirects_and_html_is_not_cached():
    c = _client()
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/index.html"
    r = c.get("/index.html")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    for name, value in SECURITY_HEADERS.items():
        assert r.headers[name] == value


def test_assets_are_served_with_headers():
    c = _client()
    r = c.get("/assets/js/api.js")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-cache"
    assert r.headers["content-security-policy"] == SECURITY_HEADERS["Content-Security-Policy"]


def test_api_keeps_priority_and_gets_headers():
    c = _client()
    r = c.get("/api/health")
    assert r.status_code == 200
    assert r.headers["x-frame-options"] == "DENY"


def test_dotfiles_and_traversal_are_refused():
    c = _client()
    assert c.get("/.gitkeep").status_code == 404
    assert c.get("/assets/.hidden").status_code == 404
    assert c.get("/../backend/app/main.py").status_code == 404
    assert c.get("/missing.html").status_code == 404
