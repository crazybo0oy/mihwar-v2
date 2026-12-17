"""Phase 4 UI journeys: criteria versions, evaluation draft and approval, gaps, opportunities, recommendation."""
import re

from playwright.sync_api import expect

from conftest import ADMIN_PW, VIEWER_PW, login_ok
from test_ui_phase2 import no_unexpected_errors

SCEN = "سيناريو اختبار الواجهة"


def open_card_tab(page, tab):
    page.goto("/index.html#/evaluation")
    page.locator("#ev-rows tr", has_text=SCEN).locator("a").click()
    expect(page.locator("#c-head h1")).to_have_text(SCEN)
    page.click(f"#tab-{tab}")


def test_p4_01_criteria_new_version(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    page.goto("/index.html#/evaluation?tab=criteria")
    expect(page.locator("#cr-rows tr")).to_have_count(10)
    expect(page.locator("#cr-total")).to_have_text("100")
    page.locator('#cr-rows tr >> nth=0').locator('[data-f="weight"]').fill("15")
    expect(page.locator("#cr-total")).to_have_text("105")
    page.fill("#cr-note", "رفع وزن جودة البيانات")
    page.click("#cr-save")
    expect(page.locator(".mh-toast.error").last).to_contain_text("100")
    page.locator('#cr-rows tr >> nth=1').locator('[data-f="weight"]').fill("5")
    page.click("#cr-save")
    expect(page.locator(".mh-toast").last).to_contain_text("إصدار جديد")
    expect(page.locator("h2", has_text="الإصدار 2")).to_be_visible()
    expect(page.locator("tbody tr", has_text="رفع وزن جودة البيانات")).to_have_count(1)
    no_unexpected_errors(page)


def test_p4_02_evaluate_and_approve(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    open_card_tab(page, "evaluation")
    expect(page.locator("#pane-evaluation")).to_contain_text("لم يعتمد أي تقييم")
    page.click("#ev-start")
    expect(page.locator("#ev-form")).to_be_visible()
    page.select_option("#ev-rate-0", "4")
    page.fill("#ev-just-0", "البطاقة مكتملة ووثائقها محدثة")
    page.select_option("#ev-rate-1", "not_applicable")
    expect(page.locator("#ev-live")).to_contain_text("4.00")
    expect(page.locator("#ev-live")).to_contain_text("نتيجة جزئية")
    page.click("#ev-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ مسودة التقييم")
    page.select_option("#ev-rate-2", "2")
    page.click("#ev-approve")  # unsaved change is saved first; then justification is missing for criterion 3
    page.click("#ea-ok")
    expect(page.locator(".mh-toast.error").last).to_contain_text("مبررات")
    expect(page.locator("#ea-form")).to_be_hidden()
    expect(page.locator(".mh-toast")).to_have_count(0, timeout=12000)
    page.fill("#ev-just-2", "التفاعلية محدودة")
    page.click("#ev-approve")
    page.click("#ea-ok")
    expect(page.locator(".mh-toast").last).to_contain_text("تم اعتماد التقييم")
    head = page.locator("#pane-evaluation .mh-eval-head").first
    expect(head).to_contain_text("3.20")  # (4×15 + 2×10) / 25
    expect(page.locator("#pane-evaluation")).to_contain_text("إصدار المعايير 2")
    expect(page.locator("#ev-form")).to_have_count(0)
    no_unexpected_errors(page)


def test_p4_03_gaps_opportunities_recommendation(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    open_card_tab(page, "improvements")
    page.click("#im-gap-add")
    page.select_option("#gp-type", index=2)
    page.select_option("#gp-sev", "high")
    page.fill("#gp-desc", "لا توجد أهداف تدريبية قابلة للقياس")
    page.click('button[form="gp-form"]')
    expect(page.locator(".mh-toast").last).to_contain_text("تم الحفظ")
    expect(page.locator("#pane-improvements")).to_contain_text("الفجوات (1)")
    # 2.0.0-b4: opportunities are change & improvement requests (register -> detail view; status via actions)
    page.click("#im-opp-add")
    page.select_option("#cr-source", "internal")
    page.select_option("#cr-type", "design_improvement")
    page.fill("#cr-desc", "صياغة أهداف قابلة للقياس")
    page.select_option("#cr-gap", index=1)
    page.select_option("#cr-pri", label="عاجلة")
    page.click('button[form="cr-form"]')
    expect(page.locator(".mh-toast").last).to_contain_text("CHG-")
    expect(page.locator("#pane-improvements")).to_contain_text("دراسة الأثر")
    page.click("#cr-back")
    expect(page.locator("#pane-improvements")).to_contain_text("طلبات التعديل والتحسين (1)")
    expect(page.locator("#pane-improvements tbody").last).to_contain_text("مسجل")
    page.click("#im-rec")
    page.select_option("#rc-rec", "improve_design")
    page.select_option("#rc-pri", label="مرتفعة")
    page.fill("#rc-just", "نتيجة التقييم في التصميم التعليمي منخفضة")
    page.click('button[form="rc-form"]')
    expect(page.locator("#pane-improvements")).to_contain_text("تطوير التصميم التعليمي")
    page.goto("/index.html#/improvements")
    page.click('[data-v="open"]')
    expect(page.locator("#op-rows tr", has_text="صياغة أهداف قابلة للقياس")).to_have_count(1)
    page.goto("/index.html#/improvements?tab=recommendations")
    expect(page.locator("#rc-dist")).to_contain_text("تطوير التصميم التعليمي: 1")
    no_unexpected_errors(page)


def test_p4_04_viewer_read_only(new_page):
    page = new_page()
    login_ok(page, "e2e.viewer", VIEWER_PW)
    open_card_tab(page, "evaluation")
    expect(page.locator("#pane-evaluation")).to_contain_text("3.20")
    expect(page.locator("#ev-start")).to_have_count(0)
    page.click("#tab-improvements")
    expect(page.locator("#pane-improvements")).to_contain_text("عرض فقط")
    expect(page.locator("#im-gap-add")).to_have_count(0)
    page.goto("/index.html#/evaluation?tab=criteria")
    expect(page.locator("#cr-save")).to_have_count(0)
    expect(page.locator('#cr-rows [data-f="weight"]')).to_have_count(0)
    no_unexpected_errors(page)
