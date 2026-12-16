"""Phase 5 UI journeys: dashboard filters, KPIs, reports + export, customisation, demo mode isolation,
import with preview/correction, full export. Runs after the phase 2-4 files (uses their scenarios)."""
import json
import re
import zipfile

from openpyxl import load_workbook
from playwright.sync_api import expect

from conftest import ADMIN_PW, VIEWER_PW, login_ok
from test_ui_phase2 import no_unexpected_errors


def stat(page, key):
    return page.locator(f'[data-card="{key}"] .mh-stat-value')


def test_p5_01_dashboard_live_cards_charts_filters(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    expect(page.locator("#dash-cards .mh-stat")).to_have_count(12)
    expect(stat(page, "total")).to_have_text(re.compile(r"^[1-9]\d*$"))
    expect(page.locator("#dash-charts canvas").first).to_be_visible()
    # a status nobody has: every count drops to 0 and percentages become "not available"
    page.select_option("#df-status_id", label="خارج الخدمة")
    expect(stat(page, "total")).to_have_text("0")
    expect(stat(page, "inventory_pct")).to_have_text("غير متوفر")
    page.click("#df-clear")
    expect(stat(page, "total")).to_have_text(re.compile(r"^[1-9]\d*$"))
    no_unexpected_errors(page)


def test_p5_02_kpis_card_edit_and_period_record(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.click('#mh-nav a[data-id="kpis"]')
    expect(page.locator("h1")).to_have_text("مؤشرات الأداء")
    expect(page.locator(".mh-kpi")).to_have_count(14)
    card = page.locator('[data-kpi="active_share"]')
    expect(card).to_contain_text("البسط")
    card.locator("[data-edit]").click()
    page.fill("#kf-target", "75")
    page.fill("#kf-owner", "رئيس القسم")
    page.click("#kf-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ بطاقة المؤشر")
    expect(page.locator('[data-kpi="active_share"]')).to_contain_text("رئيس القسم")
    page.click("#kpi-record")
    page.click("#rf-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ قياس 14 مؤشر")
    page.locator('[data-kpi="active_share"] [data-history]').click()
    expect(page.locator(".modal-body table tbody tr")).to_have_count(1)
    no_unexpected_errors(page)


def test_p5_03_reports_view_filter_export_print(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.click('#mh-nav a[data-id="reports"]')
    expect(page.locator("#rep-list a")).to_have_count(23)
    page.click('#rep-list a[data-code="comprehensive"]')
    expect(page.locator("#rep-title")).to_have_text("التقرير الشامل للسيناريوهات الافتراضية")
    expect(page.locator("#rep-date")).to_contain_text("توقيت الإمارات")
    expect(page.locator("#rep-filters-used")).to_have_text("بدون فلاتر")
    page.fill("#rf-date_from", "2020-01-01")
    page.click("#rf-apply")
    expect(page.locator("#rep-period")).to_contain_text("من 2020-01-01")
    expect(page.locator("#rep-filters-used")).to_contain_text("من تاريخ: 2020-01-01")
    with page.expect_download() as d:
        page.click("#rep-xlsx")
    with open(d.value.path(), "rb") as fh:
        ws = load_workbook(fh).active
    assert ws.sheet_view.rightToLeft and ws.cell(1, 1).value == "التقرير الشامل للسيناريوهات الافتراضية"
    with page.expect_download() as d2:
        page.click("#rep-csv")
    assert open(d2.value.path(), "rb").read().startswith(b"\xef\xbb\xbf")
    page.evaluate("window.print = () => { window.__printed = true; }")
    page.click("#rep-print")
    assert page.evaluate("window.__printed") is True
    # scenario card report needs a scenario
    page.goto("/index.html#/reports?code=scenario_card")
    expect(page.locator("#rep-body")).to_contain_text("اختر السيناريو")
    page.select_option("#rf-scenario_id", index=1)
    page.click("#rf-apply")
    expect(page.locator("#rep-table tbody tr").first).to_contain_text("الرقم المرجعي")
    no_unexpected_errors(page)


def test_p5_04_customise_dashboard_colours_and_menu(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/settings?tab=layout")
    first = page.locator("#sly-cards tbody tr").first
    first.locator('[data-f="visible"]').uncheck()
    page.locator("#sly-cards tbody tr").nth(1).locator('[data-f="title"]').fill("السيناريوهات العاملة")
    page.locator("#sly-charts tbody tr").first.locator('[data-f="type"]').select_option("pie")
    page.locator('#sly-cards tbody tr[data-key="inventory_pct"] [data-move="-1"]').click()
    page.click("#sly-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ عناصر لوحة المعلومات")
    page.goto("/index.html#/dashboard")
    expect(page.locator("#dash-cards .mh-stat")).to_have_count(11)
    expect(page.locator('[data-card="active"]')).to_contain_text("السيناريوهات العاملة")
    # menu names and sidebar colour
    page.goto("/index.html#/settings?tab=menus")
    page.fill("#sm-scenarios", "سجل المشاريع الافتراضية")
    page.click("#sm-save")
    expect(page.locator('#mh-nav a[data-id="scenarios"]')).to_contain_text("سجل المشاريع الافتراضية", timeout=8000)
    page.goto("/index.html#/settings?tab=look")
    page.fill('[data-mirror="sidebar"]', "#2A4B3C")
    page.click("#sl-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ الألوان")
    page.reload()
    page.wait_for_selector("#mh-view h1")
    assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--mh-sidebar-bg').trim()").upper() == "#2A4B3C"
    # restore defaults
    page.click("#sl-reset")
    page.click("#mh-confirm-ok")
    page.wait_for_load_state("load")
    page.wait_for_selector('#mh-nav a[data-id="scenarios"]')
    expect(page.locator('#mh-nav a[data-id="scenarios"]')).to_contain_text("سجل السيناريوهات", timeout=8000)
    page.goto("/index.html#/dashboard")
    expect(page.locator("#dash-cards .mh-stat")).to_have_count(12)
    no_unexpected_errors(page)


def test_p5_05_demo_mode_is_flagged_and_isolated(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    real = page.evaluate("fetch('/api/kpis').then(r => r.json()).then(d => JSON.stringify(d.items.map(k => [k.code, k.value])))")
    page.goto("/index.html#/settings?tab=demo")
    page.check("#sd-enabled")
    page.fill("#sd-c-total", "250")
    page.fill("#sd-c-inventory_pct", "92")
    page.fill("#sd-g-by_status", "فعال=180\nغير فعال=70")
    page.click("#sd-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم تشغيل وضع العرض التجريبي")
    page.goto("/index.html#/dashboard")
    page.reload()
    expect(page.locator("#dash-demo-banner")).to_contain_text("وضع العرض التجريبي مفعل")
    expect(page.locator("#mh-demo-flag")).to_be_visible()
    expect(stat(page, "total")).to_have_text("250")
    expect(stat(page, "inventory_pct")).to_have_text("92٪")
    after = page.evaluate("fetch('/api/kpis').then(r => r.json()).then(d => JSON.stringify(d.items.map(k => [k.code, k.value])))")
    assert after == real  # KPIs never read demo values
    page.goto("/index.html#/settings?tab=demo")
    page.uncheck("#sd-enabled")
    page.click("#sd-save")
    expect(page.locator(".mh-toast").last).to_contain_text("متوقف")
    page.goto("/index.html#/dashboard")
    page.reload()
    expect(page.locator("#dash-demo-banner")).to_have_count(0)
    expect(page.locator("#mh-demo-flag")).to_be_hidden()
    expect(stat(page, "total")).not_to_have_text("250")
    no_unexpected_errors(page)


def make_import_file(tmp_path, template_path):
    with open(template_path, "rb") as fh:
        wb = load_workbook(fh)
    ws = wb["السيناريوهات"]
    headers = [c.value for c in ws[1]]
    col = {h: i for i, h in enumerate(headers)}

    def row(**v):
        r = [""] * len(headers)
        for h, val in v.items():
            r[col[h]] = val
        return r
    ws.append(row(**{"اسم السيناريو بالعربية *": "سيناريو مستورد من الواجهة", "الحالة التشغيلية": "فعال",
                     "تتوفر ملفات مصدرية (نعم/لا)": "نعم"}))
    ws.append(row(**{"اسم السيناريو بالعربية *": "سيناريو مستورد بخطأ", "الحالة التشغيلية": "حالة خاطئة"}))
    ws.append(row(**{"اسم السيناريو بالعربية *": "سيناريو مستورد من الواجهة"}))
    out = tmp_path / "import.xlsx"
    wb.save(out)
    return str(out)


def test_p5_06_import_preview_fix_commit(new_page, tmp_path):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/settings?tab=import")
    with page.expect_download() as d:
        page.click("#imp-template")
    path = make_import_file(tmp_path, d.value.path())
    page.set_input_files("#imp-file", path)
    page.click("#imp-upload")
    expect(page.locator("#imp-valid")).to_have_text("1")
    expect(page.locator("#imp-errors")).to_have_text("1")
    expect(page.locator("#imp-dups")).to_have_text("1")
    expect(page.locator('#imp-rows tr[data-row="3"]')).to_contain_text("ليس خيارا معتمدا")
    page.locator('#imp-rows tr[data-row="3"] [data-fix]').click()
    page.fill("#fx-operational_status_id", "غير فعال")
    page.click("#fx-save")
    expect(page.locator(".mh-toast").last).to_contain_text("أصبح الصف صالحا")
    expect(page.locator("#imp-valid")).to_have_text("2")
    page.click("#imp-commit")
    page.click("#mh-confirm-ok")
    expect(page.locator(".mh-toast").last).to_contain_text("تم استيراد 2 سيناريو")
    expect(page.locator("#imp-done")).to_have_text("2")
    expect(page.locator("#imp-hist-table tbody tr").first).to_contain_text("تم الاستيراد")
    page.goto("/index.html#/scenarios")
    page.fill('input[name="q"]', "مستورد")
    expect(page.locator("#s-rows tr")).to_have_count(2)
    no_unexpected_errors(page)


def test_p5_07_full_export_zip(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/settings?tab=export")
    with page.expect_download() as d:
        page.click("#exp-all")
    z = zipfile.ZipFile(d.value.path())
    manifest = json.loads(z.read("manifest.json"))
    assert "scenarios" in manifest["load_order"] and "user_sessions" not in manifest["load_order"]
    assert "password_hash" not in z.read("data/users.csv").decode("utf-8-sig")
    no_unexpected_errors(page)


def test_p5_08_viewer_cannot_customise(new_page):
    page = new_page()
    login_ok(page, "e2e.viewer", VIEWER_PW)
    labels = page.locator("#mh-nav a span").all_inner_texts()
    assert "إعدادات النظام" not in labels and "التقارير والإحصائيات" in labels
    for url in ("/api/settings/ui", "/api/settings/demo-mode", "/api/data/export", "/api/data/imports"):
        assert page.evaluate(f"fetch('{url}').then(r => r.status)") == 403
    page.goto("/index.html#/settings")
    expect(page.locator("h1")).to_have_text("لا تتوفر صلاحية الوصول")
