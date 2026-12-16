"""Phase 1 UI journeys. Tests run in file order (they share one fresh database)."""
import re

from playwright.sync_api import expect

from conftest import ADMIN_PW, INITIAL_PW, VIEWER_PW, login, login_ok

ALLOWED_CONSOLE = (re.compile(r"status of 40[13]"),)  # expected API refusals in negative tests


def no_unexpected_errors(page):
    errs = [e for e in page.errors if not any(p.search(e) for p in ALLOWED_CONSOLE)]
    assert errs == [], errs


def test_01_login_page_is_arabic_rtl(new_page):
    page = new_page()
    page.goto("/")
    expect(page).to_have_url(re.compile(r"/index.html|/login.html"))
    page.goto("/login.html")
    assert page.get_attribute("html", "dir") == "rtl" and page.get_attribute("html", "lang") == "ar"
    expect(page.locator("h2")).to_have_text("تسجيل الدخول")
    no_unexpected_errors(page)


def test_02_wrong_password_shows_generic_error(new_page):
    page = new_page()
    login(page, "admin", "Wrong-Pass-123")
    expect(page.locator("#login-alert")).to_contain_text("اسم المستخدم أو كلمة المرور غير صحيحة")


def test_03_first_login_forces_password_change(new_page):
    page = new_page()
    login(page, "admin", INITIAL_PW)
    expect(page).to_have_url(re.compile(r"#/profile"))
    expect(page.locator(".alert-warning")).to_contain_text("يجب تغيير كلمة المرور")
    assert page.locator("#mh-nav a").count() == 0  # no menu until the password is changed
    page.fill("#pw-current", INITIAL_PW)
    page.fill("#pw-new", ADMIN_PW)
    page.fill("#pw-confirm", ADMIN_PW)
    page.click("#pw-save")
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    expect(page.locator("#mh-nav a")).to_have_count(14)
    no_unexpected_errors(page)


def test_04_dashboard_shows_live_figures_without_fake_values(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    expect(page.locator("#dash-cards .mh-stat")).to_have_count(12)
    # empty registry: counts are 0, percentages are "not available", charts say there is no data
    expect(page.locator('[data-card="total"] .mh-stat-value')).to_have_text("0")
    expect(page.locator('[data-card="inventory_pct"] .mh-stat-value')).to_have_text("غير متوفر")
    expect(page.locator('[data-chart="by_status"]')).to_contain_text("لا توجد بيانات")
    expect(page.locator("#dash-filters select")).to_have_count(6)
    no_unexpected_errors(page)


def test_05_admin_creates_user_through_ui(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.click('#mh-nav a[data-id="users"]')
    expect(page.locator("h1")).to_have_text("المستخدمون والصلاحيات")
    page.click("#u-add")
    page.fill("#uf-name", "مستخدم اطلاع للاختبار")
    page.fill("#uf-username", "e2e.viewer")
    page.fill("#uf-email", "viewer@example.org")
    page.fill("#uf-pw", VIEWER_PW)
    page.uncheck("#uf-must")
    page.check("#uf-r-viewer")
    page.click("#uf-save")
    expect(page.locator(".mh-toast")).to_contain_text("تمت إضافة المستخدم")
    page.fill("#u-search", "e2e")
    expect(page.locator("#u-rows tr")).to_have_count(1)
    expect(page.locator("#u-rows")).to_contain_text("مستخدم اطلاع للاختبار")
    no_unexpected_errors(page)


def test_06_edit_user_and_concurrent_edit_conflict(new_page):
    a = new_page()
    login_ok(a, "admin", ADMIN_PW)
    a.goto("/index.html#/users")
    a.fill("#u-search", "e2e.viewer")
    expect(a.locator("#u-rows tr")).to_have_count(1)
    b = new_page()
    login_ok(b, "admin", ADMIN_PW)
    b.goto("/index.html#/users")
    b.fill("#u-search", "e2e.viewer")
    expect(b.locator("#u-rows tr")).to_have_count(1)
    # Editor A saves first.
    a.click("#u-rows .dropdown button")
    a.click('[data-act="edit"]')
    a.fill("#uf-title", "محلل بيانات")
    a.click("#uf-save")
    expect(a.locator(".mh-toast")).to_contain_text("تم حفظ التعديلات")
    # Editor B still holds the old version and must get a conflict, not overwrite.
    b.click("#u-rows .dropdown button")
    b.click('[data-act="edit"]')
    b.fill("#uf-title", "قيمة متعارضة")
    b.click("#uf-save")
    expect(b.locator("#uf-error")).to_contain_text("تم تعديل هذا السجل من مستخدم آخر")


def test_07_viewer_sees_only_permitted_menu_and_is_blocked_server_side(new_page):
    page = new_page()
    login_ok(page, "e2e.viewer", VIEWER_PW)
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    labels = page.locator("#mh-nav a span").all_inner_texts()
    assert "المستخدمون والصلاحيات" not in labels and "سجل التدقيق الإلكتروني" not in labels
    assert "لوحة المعلومات" in labels and "سجل السيناريوهات" in labels
    page.goto("/index.html#/users")
    expect(page.locator("h1")).to_have_text("لا تتوفر صلاحية الوصول")
    status = page.evaluate("fetch('/api/users').then(r => r.status)")
    assert status == 403
    status = page.evaluate("""fetch('/api/users', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({username: 'hack.er', full_name: 'x', password: 'Hack-Pass-2026'})}).then(r => r.status)""")
    assert status == 403  # no CSRF header and no permission


def test_08_notification_for_new_user(new_page):
    page = new_page()
    login_ok(page, "e2e.viewer", VIEWER_PW)
    expect(page.locator("#mh-notif-count")).to_have_text("1")
    page.click("#mh-notif-btn")
    expect(page.locator(".mh-notif-item")).to_contain_text("مرحبا بك في نظام محور")
    page.click("#mh-notif-all")
    expect(page.locator("#mh-notif-count")).to_be_hidden()


def test_09_all_modules_delivered_no_placeholders(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    expect(page.locator("#mh-nav a")).to_have_count(14)
    expect(page.locator("#mh-nav .badge-phase")).to_have_count(0)
    page.goto("/index.html#/kpis")
    expect(page.locator("h1")).to_have_text("مؤشرات الأداء")
    expect(page.locator(".mh-placeholder")).to_have_count(0)


def test_10_role_permissions_editor_and_audit_log(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/users?tab=roles")
    card = page.locator('[data-role="viewer"]')
    card.locator('input[value="reports.export"]').check()
    card.locator('button[type="submit"]').click()
    expect(page.locator(".mh-toast")).to_contain_text("تم حفظ صلاحيات دور")
    page.goto("/index.html#/audit")
    expect(page.locator("h1")).to_have_text("سجل التدقيق الإلكتروني")
    rows = page.locator("#a-rows")
    expect(rows).to_contain_text("تغيير صلاحيات دور")
    expect(rows).to_contain_text("محاولة دخول فاشلة")
    expect(rows).to_contain_text("إضافة سجل")
    page.select_option('select[name="action"]', "login_failed")
    page.click('#a-filters button[type="submit"]')
    expect(rows.locator("tr")).to_have_count(1)
    no_unexpected_errors(page)


def test_11_sidebar_collapse_and_mobile_menu(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    page.click("#mh-toggle")
    assert "mh-collapsed" in page.get_attribute("body", "class")
    page.reload()
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    assert "mh-collapsed" in page.get_attribute("body", "class")  # remembered
    mobile = new_page(viewport={"width": 390, "height": 844})
    login_ok(mobile, "admin", ADMIN_PW)
    expect(mobile.locator("h1")).to_have_text("لوحة المعلومات")
    assert not mobile.locator("#mh-sidebar").is_visible() or mobile.locator("#mh-sidebar").bounding_box()["x"] >= 390
    mobile.click("#mh-toggle")
    expect(mobile.locator("body")).to_have_class(re.compile("mh-nav-open"))


def test_12_logout_ends_session(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    expect(page.locator("h1")).to_have_text("لوحة المعلومات")
    page.click(".mh-user-chip")
    page.click("#mh-logout")
    expect(page).to_have_url(re.compile(r"login.html\?reason=logout"))
    page.goto("/index.html#/users")
    expect(page).to_have_url(re.compile(r"login.html"))
