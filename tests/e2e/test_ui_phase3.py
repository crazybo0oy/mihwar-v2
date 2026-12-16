"""Phase 3 UI journeys: assignment, my tasks, submit, return, approve. Runs after the phase 1 and 2 files."""
import re

from playwright.sync_api import expect

from conftest import ADMIN_PW, login_ok
from test_ui_phase2 import no_unexpected_errors

EMP_PW = "E2e-Employee-Pass-2026"


def api_post(page, path, body):
    return page.evaluate("""([path, body]) => fetch('/api' + path, {method: 'POST', headers: {'Content-Type': 'application/json',
        'X-CSRF-Token': decodeURIComponent(document.cookie.match(/mihwar_csrf=([^;]+)/)[1])}, body: JSON.stringify(body)})
        .then(r => r.status)""", [path, body])


def test_p3_01_manager_assigns_sections(new_page):
    page = new_page()
    login_ok(page, "admin", ADMIN_PW)
    assert api_post(page, "/users", {"username": "e2e.employee", "full_name": "موظف الاختبار", "password": EMP_PW,
                                     "role_codes": ["employee"], "must_change_password": False}) == 201
    page.goto("/index.html#/assignments?tab=all")
    page.click("#as-new")
    page.fill("#as-scen-q", "الواجهة")
    expect(page.locator("#as-scen option")).to_have_count(1)
    page.select_option("#as-scen", index=0)
    expect(page.locator("#as-scen")).not_to_have_value("")
    opt = page.locator("#as-user option", has_text="موظف الاختبار").get_attribute("value")
    page.select_option("#as-user", value=opt)
    expect(page.locator("#as-user")).to_have_value(opt)
    expect(page.locator("#as-s-technical")).to_be_disabled()  # employees cannot take the technical tab
    page.check("#as-s-administrative")
    page.fill("#as-desc", "استكمال البيانات الإدارية")
    page.click("#as-save")
    expect(page.locator(".mh-toast").last).to_contain_text("تم توزيع التكليف ASG-")
    expect(page.locator("#aa-rows")).to_contain_text("موظف الاختبار")
    no_unexpected_errors(page)


def test_p3_02_employee_fills_assigned_section_and_submits(new_page):
    page = new_page()
    login_ok(page, "e2e.employee", EMP_PW)
    expect(page.locator("#mh-notif-count")).not_to_have_text("0")
    page.goto("/index.html#/assignments")
    expect(page.locator("tbody tr")).to_have_count(1)
    page.click("text=فتح البطاقة")
    expect(page.locator("#tab-administrative")).to_have_class(re.compile("active"))
    expect(page.locator("#pane-basic")).to_contain_text("عرض فقط")
    pane = page.locator("#pane-administrative")
    pane.locator('[name="owner_name"]').fill("مالك تجريبي")
    pane.locator('button[type="submit"]').click()
    expect(page.locator(".mh-toast").last).to_contain_text("تم حفظ البيانات الإدارية")
    # Missing-fields list jumps to the field.
    page.click("#tab-review")
    group = page.locator("#pane-review details.mh-missing-group", has_text="البيانات الإدارية")
    if group.get_attribute("open") is None:
        group.locator("summary").click()
    page.locator("#pane-review [data-jump]", has_text="الجهة المطورة").click()
    expect(page.locator("#pane-administrative [name='developer_entity']")).to_be_focused()
    page.click('[data-wf="submit"]')
    page.click("#wf-ok")
    expect(page.locator(".mh-wf-bar")).to_contain_text("بانتظار المراجعة")
    expect(page.locator("#pane-administrative")).to_contain_text("بانتظار المراجعة")
    no_unexpected_errors(page)


def test_p3_03_return_then_approve(new_page):
    admin = new_page()
    login_ok(admin, "admin", ADMIN_PW)
    admin.goto("/index.html#/review")
    expect(admin.locator("#rv-rows tr")).to_have_count(1)
    admin.click("#rv-rows a")
    admin.click('[data-wf="return"]')
    admin.click("#wf-ok")
    expect(admin.locator(".mh-toast.error").last).to_contain_text("يجب كتابة السبب")
    admin.fill("#wf-comment", "أكمل الجهة المطورة")
    admin.click("#wf-ok")
    expect(admin.locator(".mh-wf-bar")).to_contain_text("معاد للتعديل")

    emp = new_page()
    login_ok(emp, "e2e.employee", EMP_PW)
    emp.goto("/index.html#/assignments")
    expect(emp.locator("tbody")).to_contain_text("أكمل الجهة المطورة")
    emp.click("text=فتح البطاقة")
    emp.locator("#pane-administrative [name='developer_entity']").fill("فريق داخلي")
    emp.locator('#pane-administrative button[type="submit"]').click()
    expect(emp.locator(".mh-toast").last).to_contain_text("تم حفظ")
    emp.click('[data-wf="submit"]')
    emp.click("#wf-ok")
    expect(emp.locator(".mh-wf-bar")).to_contain_text("بانتظار المراجعة")

    admin.reload()
    admin.click('[data-wf="approve"]')
    admin.click("#wf-ok")
    expect(admin.locator(".mh-wf-bar")).to_contain_text("معتمد")
    expect(admin.locator('[data-wf="reopen"]')).to_be_visible()
    admin.click("#tab-review")
    expect(admin.locator(".mh-timeline li")).to_have_count(4)
    expect(admin.locator("#pane-basic")).to_contain_text("البطاقة معتمدة")

    emp.goto("/index.html#/assignments")
    emp.click('[data-v="done"]')
    expect(emp.locator("tbody")).to_contain_text("مكتمل")
    no_unexpected_errors(admin)
    no_unexpected_errors(emp)
