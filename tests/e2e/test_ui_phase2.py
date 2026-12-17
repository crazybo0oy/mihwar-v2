"""Phase 2 UI journeys: scenario registry and card. Runs after test_ui.py on the same fresh database."""
import re

from playwright.sync_api import expect

from conftest import ADMIN_PW, VIEWER_PW, login_ok
from test_ui import ALLOWED_CONSOLE

ALLOWED = (*ALLOWED_CONSOLE, re.compile(r"status of 422"))  # expected validation refusals


def no_unexpected_errors(page):
    errs = [e for e in page.errors if not any(p.search(e) for p in ALLOWED)]
    assert errs == [], errs

PDF = b"%PDF-1.4\n% e2e test file\n"


def test_p2_01_create_scenario_and_save_tabs(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.click('#mh-nav a[data-id="scenarios"]')
    expect(page.locator("h1")).to_have_text("سجل السيناريوهات")
    expect(page.locator("#s-rows")).to_contain_text("لا توجد سيناريوهات مسجلة بعد")
    page.click('a.btn-gold[href="#/scenario-new"]')
    expect(page.locator("h1")).to_have_text("إضافة سيناريو")
    page.check("#n-origin-inventory")  # 2.0.0: existing scenario (inventory) rather than a new request
    page.fill('[name="name_ar"]', "سيناريو اختبار الواجهة")
    page.fill('[name="name_en"]', "UI Test Scenario")
    page.select_option('[name="operational_status_id"]', label="قيد التطوير")
    page.click("#n-save")
    expect(page).to_have_url(re.compile(r"#/scenario\?id="))
    expect(page.locator("#c-head h1")).to_have_text("سيناريو اختبار الواجهة")
    expect(page.locator("#c-head")).to_contain_text(re.compile(r"MIH-SC-\d{4}-0001"))
    expect(page.locator(".mh-tabs .nav-link")).to_have_count(13)  # 2.0.0: + "Request & Study" + "Development" (hidden until approved)

    # Technical tab: edit, see unsaved marker, add a device row, save.
    page.click("#tab-technical")
    pane = page.locator("#pane-technical")
    pane.locator('[name="technology_id"]').select_option(label="الواقع الافتراضي")
    expect(page.locator("#tab-technical .mh-dirty-dot")).to_be_visible()
    pane.locator('[data-add="devices"]').click()
    pane.locator('.mh-list-row [name="device_text"]').fill("نظارة اختبار")
    pane.locator('.mh-list-row [name="quantity"]').fill("3")
    pane.locator('button[type="submit"]').click()
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ البيانات الفنية")
    expect(page.locator("#tab-technical .mh-dirty-dot")).to_be_hidden()
    expect(pane.locator('.mh-list-row [name="device_text"]')).to_have_value("نظارة اختبار")
    expect(page.locator("#c-head")).to_contain_text("قيد الإدخال")

    # Unsaved-change guard: dismissing the confirm keeps the user on the card.
    page.click("#tab-basic")
    page.fill('[name="keywords"]', "اختبار")
    page.once("dialog", lambda d: d.dismiss())
    page.click('#mh-nav a[data-id="dashboard"]')
    expect(page.locator("#c-head h1")).to_be_visible()
    page.locator('#pane-basic button[type="submit"]').click()
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ البيانات الأساسية")
    no_unexpected_errors(page)


def test_p2_02_usage_record_and_validation(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/scenarios")
    page.click("#s-rows tr[data-id]")
    page.click("#tab-usage")
    expect(page.locator("#usage-records")).to_contain_text("لم يتم القياس")
    page.click("#u-add")
    page.select_option('#m-record_type', "monthly")
    page.fill("#m-period_start", "2026-01-01")
    page.click("#rec-save")
    expect(page.locator(".mh-toast.error").last).to_contain_text("أدخل قيمة واحدة على الأقل")
    page.fill("#m-sessions_count", "4")
    page.fill("#m-trainees_count", "30")
    page.click("#rec-save")
    expect(page.locator("#usage-records")).to_contain_text("30")
    no_unexpected_errors(page)


def test_p2_03_attachment_upload_and_library(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/scenarios")
    page.click("#s-rows tr[data-id]")
    page.click("#tab-attachments")
    page.set_input_files("#up-file", files=[{"name": "دليل-التشغيل.pdf", "mimeType": "application/pdf", "buffer": PDF}])
    page.select_option("#up-type", label="أدلة التشغيل")
    page.click("#up-btn")
    expect(page.locator("#pane-attachments")).to_contain_text("دليل-التشغيل.pdf")
    page.set_input_files("#up-file", files=[{"name": "bad.exe", "mimeType": "application/octet-stream", "buffer": b"MZ"}])
    page.click("#up-btn")
    expect(page.locator(".mh-toast.error").last).to_contain_text("نوع الملف غير مسموح")
    page.click('#mh-nav a[data-id="documents"]')
    expect(page.locator("#d-rows")).to_contain_text("دليل-التشغيل.pdf")
    status = page.evaluate("""fetch(document.querySelector('#d-rows a[download]').href).then(r => r.status)""")
    assert status == 200
    no_unexpected_errors(page)


def test_p2_04_search_and_reference_data(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/scenarios")
    page.fill('[name="q"]', "الواجهه")  # taa marbuta / haa normalisation
    expect(page.locator("#s-rows tr[data-id]")).to_have_count(1)
    page.fill('[name="q"]', "غير موجود إطلاقا")
    expect(page.locator("#s-rows")).to_contain_text("لا توجد سيناريوهات مطابقة")
    page.click('#mh-nav a[data-id="reference"]')
    page.click('[data-cat="entity"]')
    page.click("#r-add")
    page.fill("#ri-name", "جهة اختبار الواجهة")
    page.click("#ri-save")
    expect(page.locator("#r-body")).to_contain_text("جهة اختبار الواجهة")
    no_unexpected_errors(page)


def test_p2_05_viewer_card_is_read_only(new_page):
    page = new_page()
    login_ok(page, "e2e.viewer", VIEWER_PW)
    page.goto("/index.html#/scenarios")
    expect(page.locator('a[href="#/scenario-new"]')).to_have_count(0)
    page.click("#s-rows tr[data-id]")
    expect(page.locator("#pane-basic")).to_contain_text("عرض فقط")
    expect(page.locator('#pane-basic button[type="submit"]')).to_have_count(0)
    expect(page.locator("#c-archive")).to_have_count(0)
    status = page.evaluate("""fetch(location.hash.replace('#/scenario?id=', '/api/scenarios/').split('&')[0] + '/technical',
        {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: '{"version":0}'}).then(r => r.status)""")
    assert status == 403
    no_unexpected_errors(page)


def test_p2_06_archive_and_restore(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/scenarios")
    page.click("#s-rows tr[data-id]")
    page.click("#c-archive")
    page.click("#mh-confirm-ok")
    expect(page.locator("#c-head .alert-warning")).to_contain_text("مؤرشف")
    expect(page.locator("#pane-basic")).to_contain_text("لا يمكن تعديل سيناريو مؤرشف")
    page.click("#c-restore")
    page.click("#mh-confirm-ok")
    expect(page.locator("#c-archive")).to_be_visible()
    expect(page.locator('#pane-basic button[type="submit"]')).to_be_visible()
    no_unexpected_errors(page)
