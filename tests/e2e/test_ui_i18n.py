"""Release 1.1 UI journeys: English interface and the per-user language switch.
Runs after the phase 1-5 files (needs the admin password and the e2e.viewer user they create)."""
import re

from playwright.sync_api import expect

from conftest import ADMIN_PW, VIEWER_PW, login_ok

ALLOWED_CONSOLE = (re.compile(r"status of 40[13]"),)
ARABIC = re.compile(r"[؀-ۿ]")


def no_unexpected_errors(page):
    errs = [e for e in page.errors if not any(p.search(e) for p in ALLOWED_CONSOLE)]
    assert errs == [], errs


def visible_arabic_in_menu(page):
    return [t for t in page.locator("#mh-nav a").all_inner_texts() if ARABIC.search(t)]


def test_i18n_01_login_page_switches_to_english_ltr(new_page):
    page = new_page()
    page.goto("/login.html")
    expect(page.locator("#login-lang")).to_have_text("English")
    page.click("#login-lang")
    page.wait_for_load_state("load")
    expect(page.locator("html")).to_have_attribute("dir", "ltr")
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("h2")).to_have_text("Sign in")
    assert "bootstrap.min.css" in page.get_attribute('link[href*="bootstrap"]', "href")
    no_unexpected_errors(page)


def test_i18n_02_switch_is_saved_per_user_and_survives_a_new_browser(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    page.click("#mh-lang")
    page.wait_for_selector("html[dir=ltr]")
    expect(page.locator("#mh-view h1")).to_have_text("Dashboard")
    expect(page.locator("#mh-nav a")).to_have_count(14)
    assert visible_arabic_in_menu(page) == []
    expect(page.locator("#mh-lang")).to_have_text("عربي")
    no_unexpected_errors(page)

    # a fresh browser (no local preference) opens in the language saved on the account
    other = new_page()
    login_ok(other, "admin", ADMIN_PW)
    other.wait_for_selector("html[dir=ltr]")
    expect(other.locator("#mh-view h1")).to_have_text("Dashboard")

    # the preference is per user: the viewer still gets Arabic
    viewer = new_page()
    login_ok(viewer, "e2e.viewer", VIEWER_PW)
    expect(viewer.locator("html")).to_have_attribute("dir", "rtl")
    expect(viewer.locator("#mh-view h1")).to_have_text("لوحة المعلومات")


def test_i18n_03_english_pages_render_translated(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.wait_for_selector("html[dir=ltr]")
    for route, title in [("#/scenarios", "Scenario register"), ("#/kpis", None), ("#/reports", None),
                         ("#/evaluation", None), ("#/settings", None)]:
        page.goto("/index.html" + route)
        page.wait_for_selector("#mh-view h1")
        h1 = page.locator("#mh-view h1").inner_text()
        assert not ARABIC.search(h1), (route, h1)
        if title:
            assert h1 == title
    # reference values in drop-down lists come out in English
    # (seeded values; values added later by users without an English name stay as typed)
    page.goto("/index.html#/scenario-new")
    page.wait_for_selector("#n-form select")
    opts = page.locator("#n-form select option").all_inner_texts()
    assert "Basic training" in opts and "تدريب أساسي" not in opts, opts[:20]
    assert "— choose —" in opts
    no_unexpected_errors(page)


def test_i18n_04_switch_back_to_arabic(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.wait_for_selector("html[dir=ltr]")
    page.click("#mh-lang")
    page.wait_for_selector("html[dir=rtl]")
    expect(page.locator("#mh-view h1")).to_have_text("لوحة المعلومات")
    assert "bootstrap.rtl.min.css" in page.get_attribute('link[href*="bootstrap"]', "href")
    no_unexpected_errors(page)
