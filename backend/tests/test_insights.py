"""Phase 5: dashboard, KPIs, reports, import, full export, UI customisation, isolated demo display mode."""
import csv
import io
import json
import zipfile

import pytest
from openpyxl import Workbook, load_workbook

from app.services import reports


def opts(c, cat):
    return {o["code"]: o["id"] for o in c.get("/api/reference/options", params={"category": cat}).json()[cat]}


def opt_names(c, cat):
    return {o["code"]: o["name_ar"] for o in c.get("/api/reference/options", params={"category": cat}).json()[cat]}


def new_scenario(c, name, **basic):
    r = c.post("/api/scenarios", json={"origin": "inventory", "name_ar": name, **basic})
    assert r.status_code == 201, r.text
    return r.json()


def save_technical(c, sid, **fields):
    card = c.get(f"/api/scenarios/{sid}").json()
    ver = card["sections"]["technical"]["version"]
    r = c.put(f"/api/scenarios/{sid}/technical", json={"version": ver, **fields})
    assert r.status_code == 200, r.text


# ------------------------------------------------------------------ dashboard
def test_dashboard_real_counts_filters_and_no_fake_values(admin):
    st = opts(admin, "operational_status")
    a = new_scenario(admin, "سيناريو فعال", operational_status_id=st["active"])
    new_scenario(admin, "سيناريو متوقف", operational_status_id=st["out_of_service"])
    new_scenario(admin, "سيناريو بلا حالة")
    save_technical(admin, a["id"], has_source_files=True)
    d = admin.get("/api/dashboard").json()
    assert d["demo_mode"] is False
    c = d["cards"]
    assert c["total"]["value"] == 3 and c["active"]["value"] == 1 and c["inactive"]["value"] == 1
    assert c["source_files"]["value"] == 1
    assert c["approved"]["value"] == 0 and c["inventory_pct"]["value"] == 0
    assert len(d["layout"]["cards"]) == 12 and len(d["layout"]["charts"]) == 10
    status_chart = {x["label"]: x["value"] for x in d["charts"]["by_status"]}
    assert status_chart["غير محدد"] == 1
    # 2.1.0: each figure opens the register with exactly its scenarios
    r = admin.get("/api/scenarios", params={"dash": "card:active"}).json()
    assert r["total"] == 1 and r["items"][0]["id"] == a["id"] and r["dash_title"]
    r = admin.get("/api/scenarios", params={"dash": "chart:by_status", "dash_label": "غير محدد"}).json()
    assert r["total"] == 1 and r["items"][0]["name_ar"] == "سيناريو بلا حالة"
    r = admin.get("/api/scenarios", params={"dash": "card:total", "dash_filters": f"status_id={st['active']}&x=1"}).json()
    assert r["total"] == 1
    assert admin.get("/api/scenarios", params={"dash": "card:nope"}).json()["total"] == 0
    assert admin.get("/api/scenarios", params={"dash": "bad"}).status_code == 422
    # filter by status updates every figure
    f = admin.get("/api/dashboard", params={"status_id": st["active"]}).json()
    assert f["cards"]["total"]["value"] == 1 and f["cards"]["inactive"]["value"] == 0
    # empty database: percentages are "not measured" (None), never 0
    e = admin.get("/api/dashboard", params={"status_id": st["suspended"]}).json()
    assert e["cards"]["total"]["value"] == 0 and e["cards"]["inventory_pct"]["value"] is None


def test_dashboard_scope_for_assigned_user(admin, make_user):
    new_scenario(admin, "سيناريو غير مكلف")
    emp = make_user("emp5", ["employee"])
    d = emp.get("/api/dashboard").json()
    assert d["scope"] == "assigned" and d["cards"]["total"]["value"] == 0
    assert emp.get("/api/dashboard/filter-options").json()["assignees"] == []


# ------------------------------------------------------------------ KPIs
def test_kpis_computed_with_numerator_denominator_and_period_records(admin):
    st = opts(admin, "operational_status")
    a = new_scenario(admin, "مؤشر 1", operational_status_id=st["active"])
    new_scenario(admin, "مؤشر 2", operational_status_id=st["inactive"])
    new_scenario(admin, "مؤشر 3")  # status not recorded: outside the denominator of active_share
    save_technical(admin, a["id"], has_source_files=True, has_technical_docs=False)
    k = {x["code"]: x for x in admin.get("/api/kpis").json()["items"]}
    assert len(k) == 20  # 14 registry KPIs + 6 process KPIs (2.0.0)
    assert (k["active_share"]["numerator"], k["active_share"]["denominator"], k["active_share"]["value"]) == (1, 2, 50)
    # only scenarios that answered the question count in the denominator
    assert (k["source_files"]["numerator"], k["source_files"]["denominator"]) == (1, 1)
    assert k["technical_docs"]["value"] == 0 and k["assessment_tools"]["value"] is None
    assert k["course_linked"]["denominator"] == 3
    assert k["approved_share"]["value"] == 0
    # 2.1.0: each KPI opens its own page with the scenarios behind its figures
    b = admin.get(f"/api/kpis/{k['active_share']['id']}/scenarios").json()
    assert b["kind"] == "share"
    rows = {r["id"]: r for r in b["rows"]}
    assert rows[a["id"]]["in_base"] and rows[a["id"]]["counted"]
    assert sum(r["in_base"] for r in b["rows"]) == 2 and sum(r["counted"] for r in b["rows"]) == 1
    # nothing measured yet -> None, not 0
    assert k["card_duration"]["value"] is None
    assert k["assignment_completion"]["value"] is None and k["assignment_completion"]["denominator"] == 0
    # editing a KPI card never changes the computed value
    kid = k["active_share"]["id"]
    r = admin.put(f"/api/kpis/{kid}", json={"name_ar": "نسبة الفعالة", "kpi_type": "output", "frequency": "monthly",
                                            "target": 80, "baseline": 40, "version": k["active_share"]["version"]})
    assert r.status_code == 200
    again = {x["code"]: x for x in admin.get("/api/kpis").json()["items"]}["active_share"]
    assert again["value"] == 50 and again["target"] == 80 and again["achievement_pct"] == 62.5
    for forbidden in ({"value": 99}, {"numerator": 5}):
        bad = admin.put(f"/api/kpis/{kid}", json={"name_ar": "x x x", "kpi_type": "output", "frequency": "monthly",
                                                  "version": again["version"], **forbidden})
        assert bad.status_code == 422
    # period record stores the computed figures; future period end rejected
    r = admin.post("/api/kpis/records", json={"period_start": "2026-01-01", "period_end": "2026-03-31"})
    assert r.status_code == 201 and r.json()["saved"] == 20
    hist = admin.get(f"/api/kpis/{kid}/history").json()["items"]
    assert hist[0]["numerator"] == 1 and hist[0]["denominator"] == 2 and hist[0]["value"] == 50
    assert admin.post("/api/kpis/records", json={"period_start": "2026-01-01", "period_end": "2099-01-01"}).status_code == 422


def test_kpi_permissions(admin, make_user):
    viewer = make_user("view5", ["viewer"])
    k = viewer.get("/api/kpis").json()["items"][0]
    assert viewer.put(f"/api/kpis/{k['id']}", json={"name_ar": "abc", "kpi_type": "output", "frequency": "monthly",
                                                    "version": k["version"]}).status_code == 403
    assert viewer.post("/api/kpis/records", json={"period_start": "2026-01-01", "period_end": "2026-01-31"}).status_code == 403


# ------------------------------------------------------------------ reports
def test_all_23_reports_build_and_export(admin):
    st = opts(admin, "operational_status")
    s = new_scenario(admin, "سيناريو التقارير", operational_status_id=st["active"])
    cat = admin.get("/api/reports").json()
    assert len(cat["items"]) == 29 and cat["can_export"] is True
    for item in cat["items"]:
        params = {"scenario_id": s["id"]} if item["code"] == "scenario_card" else {}
        r = admin.get(f"/api/reports/{item['code']}", params=params)
        assert r.status_code == 200, (item["code"], r.text)
        rep = r.json()
        assert rep["title"] == item["title"] and rep["generated_at"] and rep["period"]
        assert isinstance(rep["columns"], list) and rep["columns"]
    rep = admin.get("/api/reports/active", params={"status_id": st["active"], "date_from": "2020-01-01"}).json()
    assert rep["count"] == 1 and rep["period"].startswith("من 2020-01-01")
    assert {"label": "الحالة التشغيلية", "value": "فعال"} in rep["filters"]
    # Excel export: RTL sheet with extraction date, period and filters
    x = admin.get("/api/reports/active/export", params={"fmt": "xlsx", "status_id": st["active"]})
    assert x.status_code == 200 and x.content.startswith(b"PK")
    ws = load_workbook(io.BytesIO(x.content)).active
    assert ws.sheet_view.rightToLeft is True
    first = [ws.cell(i, 1).value for i in range(1, 6)]
    assert first[0] == "تقرير السيناريوهات الفعالة" and "تاريخ الاستخراج" in first and "الفلاتر" in first
    # CSV export with BOM for Arabic in Excel; missing values printed as "غير متوفر"
    c = admin.get("/api/reports/source_files/export", params={"fmt": "csv"})
    assert c.content.startswith(b"\xef\xbb\xbf")
    text = c.content.decode("utf-8-sig")
    assert "غير متوفر" in text and "الفترة" in text
    logs = admin.get("/api/audit-logs", params={"action": "export"}).json()["items"]
    assert len([x for x in logs if x["entity_type"] == "report"]) >= 2


def test_scenario_card_report_requires_scenario_and_visibility(admin, make_user):
    assert admin.get("/api/reports/scenario_card").status_code == 422
    s = new_scenario(admin, "بطاقة مخفية")
    emp = make_user("emp6", ["employee"])
    assert emp.get("/api/reports/scenario_card", params={"scenario_id": s["id"]}).status_code in (403, 404)


def test_report_permissions(admin, make_user):
    emp = make_user("emp7", ["employee"])
    assert emp.get("/api/reports").status_code == 403
    viewer = make_user("view7", ["viewer"])
    assert viewer.get("/api/reports/comprehensive").status_code == 200
    assert viewer.get("/api/reports/comprehensive/export", params={"fmt": "csv"}).status_code == 403
    assert viewer.get("/api/reports/staff_progress").status_code == 403


def test_report_values_match_kpis(admin):
    st = opts(admin, "operational_status")
    new_scenario(admin, "فعال أ", operational_status_id=st["active"])
    new_scenario(admin, "يحتاج تحديث", operational_status_id=st["needs_update"])
    k = {x["code"]: x for x in admin.get("/api/kpis").json()["items"]}
    rep = admin.get("/api/reports/needs_development").json()
    assert rep["count"] == k["needs_development"]["numerator"] == 1


# ------------------------------------------------------------------ import
def make_xlsx(rows, header=None):
    wb = Workbook()
    ws = wb.active
    from app.services.importer import COLUMNS
    ws.append(header or [h for _, h, *_ in COLUMNS])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def row(name, status="", ref="", tech="", src=""):
    from app.services.importer import COLUMNS
    vals = {"name_ar": name, "operational_status_id": status, "reference_no": ref, "technology_id": tech,
            "has_source_files": src}
    return [vals.get(k, "") for k, *_ in COLUMNS]


def test_import_template_preview_correct_commit(admin):
    t = admin.get("/api/data/import/template")
    assert t.status_code == 200
    wb = load_workbook(io.BytesIO(t.content))
    assert wb.sheetnames == ["السيناريوهات", "القوائم المعتمدة", "التعليمات"]
    existing = new_scenario(admin, "سيناريو موجود")
    st = opt_names(admin, "operational_status")
    content = make_xlsx([
        row("سيناريو مستورد 1", st["active"], src="نعم"),
        row("سيناريو مستورد 2", "حالة غير معروفة"),
        row("سيناريو موجود"),
        row("سيناريو مستورد 1"),
        row("", st["active"]),
        row("سيناريو برقم سابق", ref="OLD-2024-0007"),
    ])
    r = admin.post("/api/data/imports", files={"file": ("inventory.xlsx", content,
                                                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 201, r.text
    b = r.json()
    assert (b["total_rows"], b["valid_rows"], b["error_rows"], b["duplicate_rows"]) == (6, 2, 2, 2)
    by = {x["row_no"]: x for x in b["rows"]}
    assert by[3]["status"] == "error" and "ليس خيارا معتمدا" in by[3]["errors"][0]
    assert by[4]["status"] == "duplicate" and existing["reference_no"] in by[4]["duplicate"]
    assert by[5]["status"] == "duplicate" and "الصف 2" in by[5]["duplicate"]
    assert by[6]["errors"] == ["اسم السيناريو بالعربية إلزامي."]
    # nothing imported during preview
    assert admin.get("/api/scenarios").json()["total"] == 1
    # correct row 3 and skip row 7
    fixed = dict(by[3]["values"], operational_status_id=st["inactive"])
    r = admin.put(f"/api/data/imports/{b['id']}/rows/3", json={"values": fixed, "version": b["version"]})
    assert r.status_code == 200 and r.json()["valid_rows"] == 3
    b = r.json()
    b = admin.put(f"/api/data/imports/{b['id']}/rows/7", json={"skip": True, "version": b["version"]}).json()
    assert b["valid_rows"] == 2
    err = admin.get(f"/api/data/imports/{b['id']}/errors.csv")
    assert err.content.startswith(b"\xef\xbb\xbf") and len(list(csv.reader(io.StringIO(err.content.decode("utf-8-sig"))))) == 4
    done = admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": b["version"]})
    assert done.status_code == 200, done.text
    d = done.json()
    assert d["status"] == "committed" and d["imported_rows"] == 2 and d["result"]["skipped_by_user"] == 1
    lst = admin.get("/api/scenarios", params={"q": "مستورد"}).json()
    assert lst["total"] == 2
    sid = next(x["id"] for x in lst["items"] if x["name_ar"] == "سيناريو مستورد 1")
    card = admin.get(f"/api/scenarios/{sid}").json()
    assert card["sections"]["technical"]["has_source_files"] is True
    # a committed batch is closed; history is kept
    assert admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": d["version"]}).status_code == 409
    hist = admin.get("/api/data/imports").json()["items"]
    assert hist[0]["imported_rows"] == 2
    # 2.1.0: imported scenarios get their first stage-history row, so the scenario report shows a journey
    rep = admin.get(f"/api/scenarios/{sid}/performance").json()
    assert rep["timeline"]["has_history"] and len(rep["timeline"]["journey"]) == 1


def test_import_keeps_old_reference_and_counter_skips_it(admin):
    from datetime import datetime
    year = datetime.now().year
    ref = f"MIH-SC-{year}-0002"
    content = make_xlsx([row("سيناريو قديم", ref=ref)])
    b = admin.post("/api/data/imports", files={"file": ("a.xlsx", content, "application/octet-stream")}).json()
    admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": b["version"]})
    one = new_scenario(admin, "جديد 1")
    two = new_scenario(admin, "جديد 2")
    assert one["reference_no"].endswith("-0001") and two["reference_no"].endswith("-0003")


def test_import_adds_new_entity_and_fills_empty_fields_of_existing(admin):
    """2.1.0: unknown entity is added on confirm; a row matching an existing scenario fills only empty fields."""
    from app.services.importer import COLUMNS
    keys = [k for k, *_ in COLUMNS]

    def full(**vals):
        return [vals.get(k, "") for k in keys]

    st = opt_names(admin, "operational_status")
    existing = new_scenario(admin, "سيناريو قائم للتحديث", keywords="كلمة أصلية")  # must NOT be overwritten
    sid = existing["id"]
    content = make_xlsx([
        full(name_ar="سيناريو قائم للتحديث", keywords="كلمة من الملف", requesting_entity_id="جهة جديدة من الاستيراد",
             description="وصف من الملف"),
        full(name_ar="سيناريو جديد بجهة جديدة", requesting_entity_id="جهة جديدة من الاستيراد",
             operational_status_id=st["active"]),
        full(name_ar="سيناريو قائم للتحديث", description="صف ثان لنفس السيناريو"),
        full(name_ar="سيناريو بقيمة خاطئة", operational_status_id="حالة غير موجودة"),
    ])
    b = admin.post("/api/data/imports", files={"file": ("ent.xlsx", content, "application/octet-stream")}).json()
    by = {x["row_no"]: x for x in b["rows"]}
    assert by[2]["status"] == "update" and by[2]["update_of"] == existing["reference_no"]
    assert "الكلمات المفتاحية" not in by[2]["warnings"][0] and "الجهة الطالبة" in by[2]["warnings"][0]
    assert by[3]["status"] == "valid" and any("ستضاف" in w for w in by[3]["warnings"])
    assert by[4]["status"] == "duplicate"
    assert by[5]["status"] == "error"  # system lists (e.g. operational status) are never extended
    assert b["valid_rows"] == 2 and b["update_rows"] == 1
    # nothing written during preview
    ents = admin.get("/api/reference/items", params={"category": "entity"}).json()
    assert not any(e["name_ar"] == "جهة جديدة من الاستيراد" for e in ents)
    d = admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": b["version"]}).json()
    assert d["status"] == "committed" and d["imported_rows"] == 1
    assert d["result"]["updated"] == 1 and d["result"]["new_entities"] == ["جهة جديدة من الاستيراد"]
    ents = admin.get("/api/reference/items", params={"category": "entity"}).json()
    assert sum(1 for e in ents if e["name_ar"] == "جهة جديدة من الاستيراد") == 1  # added once, used twice
    after = admin.get(f"/api/scenarios/{sid}").json()
    assert after["basic"]["keywords"] == "كلمة أصلية"          # not overwritten
    assert after["basic"]["description"] == "وصف من الملف"    # was empty, filled
    assert after["sections"]["administrative"]["requesting_entity_id"]
    assert admin.get("/api/scenarios", params={"q": "سيناريو قائم للتحديث"}).json()["total"] == 1  # no duplicate created
    # importing the same file again: nothing left to fill -> duplicates only
    b2 = admin.post("/api/data/imports", files={"file": ("ent.xlsx", content, "application/octet-stream")}).json()
    assert {x["row_no"]: x["status"] for x in b2["rows"]}[2] == "duplicate"


def test_import_csv_bad_files_and_permission(admin, make_user):
    from app.services.importer import COLUMNS
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([h for _, h, *_ in COLUMNS])
    w.writerow(row("سيناريو CSV"))
    r = admin.post("/api/data/imports", files={"file": ("a.csv", buf.getvalue().encode("utf-8-sig"), "text/csv")})
    assert r.status_code == 201 and r.json()["valid_rows"] == 1
    assert admin.post("/api/data/imports", files={"file": ("a.txt", b"x", "text/plain")}).status_code == 422
    assert admin.post("/api/data/imports", files={"file": ("a.xlsx", b"not excel", "application/octet-stream")}).status_code == 422
    assert admin.post("/api/data/imports", files={"file": ("a.xlsx", make_xlsx([["x"]], header=["عمود"]),
                                                           "application/octet-stream")}).status_code == 422
    cancel = admin.post(f"/api/data/imports/{r.json()['id']}/cancel", json={"version": r.json()["version"]})
    assert cancel.json()["status"] == "cancelled"
    head = make_user("head5", ["section_head"])
    assert head.get("/api/data/import/template").status_code == 403
    assert head.get("/api/data/export").status_code == 403


# ------------------------------------------------------------------ full export
def test_full_export_keeps_ids_and_relations_without_secrets(admin):
    s = new_scenario(admin, "سيناريو للتصدير")
    save_technical(admin, s["id"], has_source_files=True)
    r = admin.get("/api/data/export")
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.content))
    manifest = json.loads(z.read("manifest.json"))
    order = manifest["load_order"]
    assert "user_sessions" not in order and "login_attempts" not in order
    assert order.index("scenarios") < order.index("scenario_technical_details")
    users = z.read("data/users.csv").decode("utf-8-sig")
    assert "password_hash" not in users and "argon2" not in users
    scen = list(csv.DictReader(io.StringIO(z.read("data/scenarios.csv").decode("utf-8-sig"))))
    assert scen[0]["id"] == s["id"] and scen[0]["reference_no"] == s["reference_no"]
    tech = list(csv.DictReader(io.StringIO(z.read("data/scenario_technical_details.csv").decode("utf-8-sig"))))
    assert tech[0]["scenario_id"] == s["id"] and tech[0]["has_source_files"] == "1"
    assert manifest["tables"]["scenarios"]["rows"] == 1
    assert {"column": "scenario_id", "references": "scenarios.id"} in manifest["tables"]["scenario_technical_details"]["foreign_keys"]


# ------------------------------------------------------------------ customisation
def test_ui_customisation_validate_save_reset(admin, make_user, client):
    g = admin.get("/api/settings/ui").json()
    cfg = g["config"]
    cfg["colors"]["sidebar"] = "#223344"
    cfg["font"] = {"family": "Tahoma", "size": 16}
    cfg["menu_labels"] = {"scenarios": "سجل المشاريع"}
    cfg["cards"] = list(reversed(cfg["cards"]))
    cfg["cards"][0]["visible"] = False
    cfg["cards"][1]["title"] = "عنوان مخصص"
    cfg["charts"][0]["type"] = "pie"
    r = admin.put("/api/settings/ui", json={"config": cfg, "version": g["version"]})
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["config"]["colors"]["sidebar"] == "#223344" and saved["config"]["cards"][0]["key"] == "inventory_pct"
    pub = client.get("/api/ui-config").json()  # public, no login: used by the login page
    assert pub["font"]["family"] == "Tahoma" and pub["menu_labels"]["scenarios"] == "سجل المشاريع"
    d = admin.get("/api/dashboard").json()
    assert d["layout"]["cards"][0]["visible"] is False and d["layout"]["cards"][1]["title"] == "عنوان مخصص"
    # stale version, bad colour, CSS injection attempts, unknown chart type
    assert admin.put("/api/settings/ui", json={"config": cfg, "version": g["version"]}).status_code == 409
    bad = json.loads(json.dumps(saved["config"]))
    bad["colors"]["navy"] = "red;background:url(x)"
    assert admin.put("/api/settings/ui", json={"config": bad, "version": saved["version"]}).status_code == 422
    bad = json.loads(json.dumps(saved["config"]))
    bad["font"]["family"] = "x'; }"
    assert admin.put("/api/settings/ui", json={"config": bad, "version": saved["version"]}).status_code == 422
    bad = json.loads(json.dumps(saved["config"]))
    bad["charts"][0]["type"] = "radar3d"
    assert admin.put("/api/settings/ui", json={"config": bad, "version": saved["version"]}).status_code == 422
    # identity texts
    r = admin.put("/api/settings/identity", json={"system_subtitle": "سجل تجريبي"})
    assert r.json()["identity"]["system_subtitle"] == "سجل تجريبي"
    assert admin.put("/api/settings/identity", json={"system_name_ar": ""}).status_code == 422
    # restore defaults
    reset = admin.post("/api/settings/ui/reset").json()
    assert reset["config"]["colors"]["sidebar"] == "#102B46" and reset["config"]["cards"][0]["key"] == "total"
    viewer = make_user("view8", ["viewer"])
    assert viewer.get("/api/settings/ui").status_code == 403


PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def test_logo_upload_type_check(admin, client):
    assert client.get("/api/branding/logo").status_code == 404
    assert admin.post("/api/settings/logo", files={"file": ("x.svg", b"<svg onload=alert(1)>", "image/svg+xml")}).status_code == 422
    assert admin.post("/api/settings/logo", files={"file": ("l.png", PNG, "image/png")}).status_code == 200
    assert client.get("/api/ui-config").json()["has_logo"] is True
    got = client.get("/api/branding/logo")
    assert got.status_code == 200 and got.content == PNG
    admin.delete("/api/settings/logo")
    assert client.get("/api/ui-config").json()["has_logo"] is False


# ------------------------------------------------------------------ demo display mode isolation
def test_demo_mode_isolated_from_real_data(admin, make_user):
    st = opts(admin, "operational_status")
    new_scenario(admin, "حقيقي", operational_status_id=st["active"])
    real_kpis = admin.get("/api/kpis").json()
    real_report = admin.get("/api/reports/executive").json()
    g = admin.get("/api/settings/demo-mode").json()
    assert g["enabled"] is False and len(g["cards_def"]) == 12
    r = admin.put("/api/settings/demo-mode", json={
        "enabled": True, "cards": {"total": 120, "inventory_pct": 87.5},
        "charts": {"by_status": [{"label": "فعال", "value": 80}, {"label": "غير فعال", "value": 40}]},
        "version": g["version"]})
    assert r.status_code == 200, r.text
    d = admin.get("/api/dashboard").json()
    assert d["demo_mode"] is True and d["cards"]["total"]["value"] == 120 and d["cards"]["inventory_pct"]["value"] == 87.5
    assert d["charts"]["by_status"][0]["value"] == 80
    # KPIs and reports never use demo values
    assert admin.get("/api/kpis").json()["items"] == real_kpis["items"]
    rep = admin.get("/api/reports/executive").json()
    assert rep["rows"] == real_report["rows"]
    assert admin.get("/api/scenarios").json()["total"] == 1
    # validation and permissions
    v = admin.get("/api/settings/demo-mode").json()["version"]
    assert admin.put("/api/settings/demo-mode", json={"enabled": True, "cards": {"inventory_pct": 150},
                                                     "version": v}).status_code == 422
    assert admin.put("/api/settings/demo-mode", json={"enabled": True, "cards": {"hacked": 1},
                                                     "version": v}).status_code == 422
    head = make_user("head8", ["section_head"])
    assert head.put("/api/settings/demo-mode", json={"enabled": False, "version": v}).status_code == 403
    # switch off: real values again
    admin.put("/api/settings/demo-mode", json={"enabled": False, "cards": {}, "charts": {}, "version": v})
    d = admin.get("/api/dashboard").json()
    assert d["demo_mode"] is False and d["cards"]["total"]["value"] == 1
    actions = [x["note"] for x in admin.get("/api/audit-logs", params={"entity_type": "demo_mode"}).json()["items"]]
    assert "تشغيل" in actions and "إيقاف" in actions


def test_report_catalog_complete():
    assert len(reports.CATALOG) == 29


def test_import_training_data_and_new_classifications(admin):
    """2.1.0: classifications are added on confirm (sub-category under the row's main category); training
    fields, objectives and skills fill empty values only."""
    from app.services.importer import COLUMNS
    keys = [k for k, *_ in COLUMNS]

    def full(**vals):
        return [vals.get(k, "") for k in keys]

    existing = new_scenario(admin, "سيناريو تدريبي قائم")
    sid = existing["id"]
    content = make_xlsx([
        full(name_ar="سيناريو تدريبي قائم", main_category_id="تصنيف رئيسي جديد", sub_category_id="تصنيف فرعي جديد",
             training_type_id="توعية وتعليم", simulation_type_id="جولة استكشافية", target_group_id="فئة جديدة",
             training_need="الحاجة من الملف", trainees_per_session="2", delivery_method="فردي",
             objectives="الهدف الأول\nالهدف الثاني", skills="- مهارة أ\n- مهارة ب",
             engine_id="محرك جديد", engine_version="5.0", multi_user="نعم", supports_arabic="لا",
             min_specs="RTX 3080", technical_notes="Blender", devices="Meta Quest 3\nPC"),
        full(name_ar="سيناريو بعدد خاطئ", trainees_per_session="صفر"),
    ])
    b = admin.post("/api/data/imports", files={"file": ("t.xlsx", content, "application/octet-stream")}).json()
    by = {x["row_no"]: x for x in b["rows"]}
    assert by[2]["status"] == "update"
    assert any("التصنيفات الفرعية" in w for w in by[2]["warnings"])
    assert by[3]["status"] == "error"
    d = admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": b["version"]}).json()
    assert d["result"]["updated"] == 1
    card = admin.get(f"/api/scenarios/{sid}").json()
    tr = card["sections"]["training"]
    assert tr["training_need"] == "الحاجة من الملف" and tr["trainees_per_session"] == 2 and tr["target_group_id"]
    assert [o["objective_text"] for o in tr["objectives"]] == ["الهدف الأول", "الهدف الثاني"]
    assert [x["skill_text"] for x in tr["skills"]] == ["مهارة أ", "مهارة ب"]
    te = card["sections"]["technical"]
    assert te["engine_id"] and te["engine_version"] == "5.0" and te["multi_user"] is True and te["supports_arabic"] is False
    assert te["min_specs"] == "RTX 3080" and te["technical_notes"] == "Blender"
    assert [x["device_text"] for x in te["devices"]] == ["Meta Quest 3", "PC"]
    mains = admin.get("/api/reference/items", params={"category": "scenario_category"}).json()
    subs = admin.get("/api/reference/items", params={"category": "scenario_subcategory"}).json()
    main = next(m for m in mains if m["name_ar"] == "تصنيف رئيسي جديد")
    sub = next(x for x in subs if x["name_ar"] == "تصنيف فرعي جديد")
    assert sub["parent_id"] == main["id"] and card["basic"]["sub_category_id"] == sub["id"]
    # a second file never replaces what is already there
    again = make_xlsx([full(name_ar="سيناريو تدريبي قائم", training_need="قيمة أخرى", objectives="هدف آخر")])
    b2 = admin.post("/api/data/imports", files={"file": ("t2.xlsx", again, "application/octet-stream")}).json()
    assert b2["rows"][0]["status"] == "duplicate"


def test_import_history_remove_keeps_scenarios(admin, make_user):
    from app.services.importer import COLUMNS
    content = make_xlsx([[{"name_ar": "سيناريو من عملية محذوفة"}.get(k, "") for k, *_ in COLUMNS]])
    b = admin.post("/api/data/imports", files={"file": ("del.xlsx", content, "application/octet-stream")}).json()
    admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": b["version"]})
    head = make_user("head-del", ["section_head"])
    assert head.delete(f"/api/data/imports/{b['id']}").status_code == 403
    assert admin.delete(f"/api/data/imports/{b['id']}").status_code == 204
    assert all(x["id"] != b["id"] for x in admin.get("/api/data/imports").json()["items"])
    assert admin.get(f"/api/data/imports/{b['id']}").status_code == 404
    assert admin.get("/api/scenarios", params={"q": "سيناريو من عملية محذوفة"}).json()["total"] == 1


# ------------------------------------------------------------------ performance report (2.1.0)
def test_performance_report_period_and_sections(admin, make_user):
    tt = opts(admin, "training_type")
    st = opts(admin, "operational_status")
    new_scenario(admin, "سيناريو أداء 1", training_type_id=list(tt.values())[0], operational_status_id=st["active"])
    new_scenario(admin, "سيناريو أداء 2")
    r = admin.get("/api/performance")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["summary"]["total"] == 2 and d["summary"]["active"] == 1
    assert sum(x["value"] for x in d["training_type"]) == 2
    assert {"category", "technology", "engine", "trend", "dev", "changes", "results", "kpis"} <= set(d)
    assert len(d["kpis"]) >= 14
    assert d["ip"]["with"] == 0 and d["ip"]["without"] == 2 and len(d["ip"]["items"]) == 2
    # a period in the far past holds nothing
    d = admin.get("/api/performance", params={"date_from": "2001-01-01", "date_to": "2001-12-31"}).json()
    assert d["summary"]["total"] == 0 and d["period"]["from"] == "2001-01-01"
    u = make_user("perf6", ["employee"])
    assert u.get("/api/performance").status_code in (200, 403)


def test_performance_word_export(admin):
    import base64
    new_scenario(admin, "سيناريو تصدير")
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + bytes(64)).decode()
    # a real 1x1 PNG so python-docx can read it
    good = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
    r = admin.post("/api/performance/export", json={"charts": {"training_type": good, "trend": good}})
    assert r.status_code == 200, r.text
    from docx import Document
    doc = Document(io.BytesIO(r.content))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "تقرير قسم التصميم في التطوير" in text and "الملكية الفكرية" in text
    assert len(doc.inline_shapes) == 2
    bad = admin.post("/api/performance/export", json={"charts": {"x": "data:image/svg+xml;base64," + png}})
    assert bad.status_code == 422


def test_scenario_performance_report_parts_and_word(admin, make_user):
    s = new_scenario(admin, "سيناريو تقرير الأداء")
    r = admin.get(f"/api/scenarios/{s['id']}/performance")
    assert r.status_code == 200, r.text
    d = r.json()
    assert [p["title"] for p in d["parts"]] == ["الخلاصة والقرار", "الخط الزمني والتكلفة", "الاستخدام والنتائج والأثر",
                                                "التقييم", "طلبات التعديل", "الوثائق والملكية الفكرية والتسليم",
                                                "ملحق: اكتمال البيانات"]
    assert d["summary"]["health"] in ("good", "watch", "risk") and d["summary"]["notes"]
    # nothing measured: shown as "not measured", never zero
    usage = next(p for p in d["parts"] if p["title"] == "الاستخدام والنتائج والأثر")["blocks"][1]["rows"]
    assert usage[0] == ["الجلسات", "لم يتم القياس"]
    assert d["summary"]["ip"] is False and any("ملكية فكرية" in n for n in d["summary"]["all_notes"])
    w = admin.get(f"/api/scenarios/{s['id']}/performance/export")
    assert w.status_code == 200 and w.headers["content-type"].startswith("application/vnd.openxmlformats")
    from docx import Document
    text = "\n".join(p.text for p in Document(io.BytesIO(w.content)).paragraphs)
    assert "الخلاصة والقرار" in text and "ملحق: اكتمال البيانات" in text
    # a user who cannot see the scenario gets nothing
    other = make_user("srview", ["employee"])
    assert other.get(f"/api/scenarios/{s['id']}/performance").status_code in (403, 404)


def test_missing_sheet_candidates_build_and_word(admin, make_user):
    a = new_scenario(admin, "سيناريو نواقص أول")
    b = new_scenario(admin, "سيناريو نواقص ثان")
    c = admin.get("/api/missing-sheet/candidates").json()["items"]
    row = next(x for x in c if x["id"] == a["id"])
    assert row["missing"] > 0 and row["docs_missing"] == 8 and row["pct"] is not None
    r = admin.post("/api/missing-sheet", json={"ids": [a["id"], b["id"]]})
    assert r.status_code == 200, r.text
    d = r.json()
    assert [s["name"] for s in d["sheets"]] == ["سيناريو نواقص أول", "سيناريو نواقص ثان"]
    s0 = d["sheets"][0]
    assert s0["sections"] and "وثيقة المتطلبات (SRS)" in s0["docs"] and "وثيقة الملكية الفكرية" in s0["docs"]
    fields = [f for sec in s0["sections"] for f in sec["fields"]]
    assert any(f["bool"] for f in fields) and any(not f["bool"] for f in fields)
    # an SRS draft in the system removes it from the missing documents
    assert admin.post(f"/api/scenarios/{a['id']}/srs", json={}).status_code in (200, 201)
    s0 = admin.post("/api/missing-sheet", json={"ids": [a["id"]]}).json()["sheets"][0]
    assert "وثيقة المتطلبات (SRS)" not in s0["docs"]
    w = admin.post("/api/missing-sheet/export", json={"ids": [a["id"], b["id"]]})
    assert w.status_code == 200
    from docx import Document
    text = "\n".join(p.text for p in Document(io.BytesIO(w.content)).paragraphs)
    assert "ورقة النواقص" in text and "سيناريو نواقص ثان" in text
    assert admin.post("/api/missing-sheet", json={"ids": []}).status_code == 422
    # scenarios the user cannot see are left out
    other = make_user("msview", ["employee"])
    o = other.post("/api/missing-sheet", json={"ids": [a["id"]]})
    assert o.status_code == 403 or o.json()["sheets"] == []


def test_scenario_files_register(admin):
    """2.1.0: the card records where each kind of scenario file is kept (no upload); the missing sheet lists kinds
    without a place and the department report shows whether the source project place is recorded."""
    s = new_scenario(admin, "سيناريو سجل الملفات")
    kinds = opts(admin, "scenario_file_type")
    assert {"source_project", "build", "models_3d", "audio", "video", "licenses"} <= set(kinds)
    sheet = admin.post("/api/missing-sheet", json={"ids": [s["id"]]}).json()["sheets"][0]
    assert len(sheet["files"]) == len(kinds) and sheet["files"][0]["en"]
    r = admin.put(f"/api/scenarios/{s['id']}/technical", json={"version": 0, "files": [
        {"file_type_id": kinds["source_project"], "storage_type": "server", "location": r"\\srv\\vr\\scenario",
         "file_version": "1.2", "holder": "المبرمج", "last_backup_date": "2026-12-01"},
        {"file_type_id": kinds["build"], "storage_type": "vendor"}]})
    assert r.status_code == 200, r.text
    files = r.json()["sections"]["technical"]["files"]
    assert [f["file_version"] for f in files] == ["1.2", None]
    assert admin.put(f"/api/scenarios/{s['id']}/technical", json={"version": 1, "files": [{"location": "x"}]}).status_code == 422
    assert admin.put(f"/api/scenarios/{s['id']}/technical", json={"version": 1, "files": [
        {"file_type_id": kinds["audio"], "storage_type": "floppy"}]}).status_code == 422
    sheet = admin.post("/api/missing-sheet", json={"ids": [s["id"]]}).json()["sheets"][0]
    names = [f["label"] for f in sheet["files"]]
    assert len(names) == len(kinds) - 1 and not any("المصدري" in n for n in names)  # build has no path: still missing
    p = admin.get("/api/performance").json()
    item = next(x for x in p["source"]["items"] if x["id"] == s["id"])
    assert item["has"] and item["place"] == "مجلد على السيرفر"
