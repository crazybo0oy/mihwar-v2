"""End-to-end UI tests (Playwright) against a running MIHWAR stack.

Environment:
  MIHWAR_E2E_URL              base URL (default http://localhost:8080)
  MIHWAR_E2E_ADMIN_PASSWORD   the initial admin password of a FRESH database
Run against a disposable stack only: the tests change the admin password.
"""
import os

import pytest
from playwright.sync_api import sync_playwright

BASE = os.environ.get("MIHWAR_E2E_URL", "http://localhost:8080")
INITIAL_PW = os.environ.get("MIHWAR_E2E_ADMIN_PASSWORD", "")
ADMIN_PW = "E2e-Root-Pass-2026"
VIEWER_PW = "E2e-Viewer-Pass-2026"


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def new_page(browser):
    contexts = []

    def make(**kw):
        ctx = browser.new_context(base_url=BASE, locale="ar-AE", timezone_id="Asia/Dubai", **kw)
        contexts.append(ctx)
        page = ctx.new_page()
        page.errors = []
        page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        return page

    yield make
    for c in contexts:
        c.close()


def login(page, username, password):
    page.goto("/login.html")
    page.fill("#username", username)
    page.fill("#password", password)
    page.click("#login-btn")


def login_ok(page, username, password):
    login(page, username, password)
    page.wait_for_url("**/index.html**")
    page.wait_for_selector("#mh-view h1")
