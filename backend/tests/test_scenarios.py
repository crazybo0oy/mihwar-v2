import datetime as dt

import pytest


def opts(c, *cats):
    r = c.get("/api/reference/options", params=[("category", x) for x in cats])
    assert r.status_code == 200, r.text
    return r.json()


def opt(c, cat, code):
    return next(o["id"] for o in opts(c, cat)[cat] if o["code"] == code)


def create(c, name="سيناريو الإسعافات الأولية", **extra):
    r = c.post("/api/scenarios", json={"origin": "inventory", "name_ar": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_reference_numbers_are_sequential(admin):
    year = dt.datetime.now(dt.timezone(dt.timedelta(hours=4))).year
    a, b = create(admin), create(admin, "سيناريو ثان")
    assert a["reference_no"] == f"MIH-SC-{year}-0001"
    assert b["reference_no"] == f"MIH-SC-{year}-0002"


def test_system_reference_options_seeded(admin):
    o = opts(admin, "operational_status", "technology", "document_type")
    assert {"active", "in_development"} <= {x["code"] for x in o["operational_status"]}
    assert len(o["technology"]) >= 5 and len(o["document_type"]) >= 5


def test_card_and_tab_saves_are_independent(admin):
    s = create(admin)
    card = admin.get(f"/api/scenarios/{s['id']}").json()
    assert card["basic"]["data_status"] == "not_started"
    assert card["sections"]["technical"] == {"version": 0, "devices": [], "files": []}
    tech = opt(admin, "technology", "vr")
    r = admin.put(f"/api/scenarios/{s['id']}/technical", json={
        "version": 0, "technology_id": tech, "supports_arabic": True,
        "devices": [{"device_text": "نظارة واقع افتراضي", "quantity": 4}]})
    assert r.status_code == 200, r.text
    card = r.json()
    assert card["sections"]["technical"]["version"] == 1
    assert card["sections"]["technical"]["devices"][0]["quantity"] == 4
    assert card["basic"]["data_status"] == "in_progress"
    assert card["refs"][tech]["code"] == "vr"
    # Saving a tab did not bump the basic version, so an open basic form is still valid.
    r = admin.put(f"/api/scenarios/{s['id']}/basic", json={"name_ar": "اسم معدل", "version": card["basic"]["version"]})
    assert r.status_code == 200, r.text
    # Training tab with child lists
    r = admin.put(f"/api/scenarios/{s['id']}/training", json={
        "version": 0, "training_need": "حاجة تدريبية",
        "objectives": [{"objective_text": "هدف أول", "is_measurable": True}, {"objective_text": "هدف ثان"}],
        "skills": [{"skill_text": "مهارة"}], "courses": []})
    assert r.status_code == 200, r.text
    assert [o["objective_text"] for o in r.json()["sections"]["training"]["objectives"]] == ["هدف أول", "هدف ثان"]


def test_version_conflict(admin):
    s = create(admin)
    v = admin.get(f"/api/scenarios/{s['id']}").json()["basic"]["version"]
    assert admin.put(f"/api/scenarios/{s['id']}/basic", json={"name_ar": "أ ب", "version": v}).status_code == 200
    r = admin.put(f"/api/scenarios/{s['id']}/basic", json={"name_ar": "ج د", "version": v})
    assert r.status_code == 409 and r.json()["error"]["code"] == "version_conflict"
    assert admin.put(f"/api/scenarios/{s['id']}/design", json={"version": 0}).status_code == 200
    assert admin.put(f"/api/scenarios/{s['id']}/design", json={"version": 0}).status_code == 409


def test_validation_rules(admin):
    s = create(admin)
    r = admin.put(f"/api/scenarios/{s['id']}/results", json={"version": 0, "pass_rate": 80})
    assert r.status_code == 422  # measured value without a data source
    r = admin.put(f"/api/scenarios/{s['id']}/results", json={"version": 0, "pass_rate": 120, "data_source": "x"})
    assert r.status_code == 422
    r = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "اختبار", "dev_start_date": "2026-05-01", "dev_end_date": "2026-01-01"})
    assert r.status_code == 422
    r = admin.put(f"/api/scenarios/{s['id']}/basic", json={"name_ar": "اختبار", "version": 1, "unknown": 1})
    assert r.status_code == 422
    r = admin.post(f"/api/scenarios/{s['id']}/impact-records", json={
        "record_kind": "impact", "impact_area": "operational", "description": "أثر", "evidence": ""})
    assert r.status_code == 422  # evidence is mandatory


def test_section_permissions(admin, make_user):
    s = create(admin)
    viewer = make_user("viewer.sc", ["viewer"])
    assert viewer.get(f"/api/scenarios/{s['id']}").status_code == 200
    card = viewer.get(f"/api/scenarios/{s['id']}").json()
    assert not any(card["permissions"][k] for k in ("basic", "technical", "archive", "upload"))
    assert viewer.put(f"/api/scenarios/{s['id']}/technical", json={"version": 0}).status_code == 403
    assert viewer.post("/api/scenarios", json={"origin": "inventory", "name_ar": "ممنوع"}).status_code == 403
    assert viewer.post(f"/api/scenarios/{s['id']}/archive", json={"version": 1}).status_code == 403
    # Programmers only see assigned scenarios; assignments arrive in phase 3, so none yet.
    prog = make_user("prog.sc", ["programmer"])
    assert prog.get("/api/scenarios").json()["total"] == 0
    assert prog.get(f"/api/scenarios/{s['id']}").status_code == 404
    head = make_user("head.sc", ["section_head"])
    assert head.put(f"/api/scenarios/{s['id']}/technical", json={"version": 0}).status_code == 200


def test_archive_and_restore(admin):
    s = create(admin)
    v = admin.get(f"/api/scenarios/{s['id']}").json()["basic"]["version"]
    r = admin.post(f"/api/scenarios/{s['id']}/archive", json={"version": v})
    assert r.status_code == 200, r.text
    card = admin.get(f"/api/scenarios/{s['id']}").json()
    assert card["basic"]["archived_at"] and card["basic"]["created_at"]
    assert not card["permissions"]["basic"] and not card["permissions"]["upload"]
    assert admin.get("/api/scenarios").json()["total"] == 0
    assert admin.get("/api/scenarios", params={"status": "archived"}).json()["total"] == 1
    assert admin.put(f"/api/scenarios/{s['id']}/design", json={"version": 0}).status_code == 403
    r = admin.post(f"/api/scenarios/{s['id']}/restore", json={"version": r.json()["version"]})
    assert r.status_code == 200
    assert admin.get("/api/scenarios").json()["total"] == 1
    actions = [e["action"] for e in admin.get("/api/audit-logs", params={"entity_type": "scenario"}).json()["items"]]
    assert {"create", "archive", "restore"} <= set(actions)


def test_search_and_filters(admin):
    active = opt(admin, "operational_status", "active")
    a = create(admin, "التعامل مع الحرائق", name_en="Fire Response", operational_status_id=active, keywords="إطفاء")
    create(admin, "إدارة الحشود", name_en="Crowd Management", created_on="2024-03-01")

    def names(**p):
        return [i["name_ar"] for i in admin.get("/api/scenarios", params=p).json()["items"]]

    assert names(q="الحرائق") == ["التعامل مع الحرائق"]
    assert names(q="الحرائق".replace("ا", "أ", 1)) == ["التعامل مع الحرائق"]  # hamza-insensitive
    assert names(q="fire") == ["التعامل مع الحرائق"]
    assert names(q="اطفاء") == ["التعامل مع الحرائق"]
    assert names(q=a["reference_no"].lower()) == ["التعامل مع الحرائق"]
    assert names(operational_status_id=active) == ["التعامل مع الحرائق"]
    assert names(year=2024) == ["إدارة الحشود"]
    assert names(sort="name_ar") == ["إدارة الحشود", "التعامل مع الحرائق"]
    page = admin.get("/api/scenarios", params={"page_size": 1, "page": 2}).json()
    assert page["total"] == 2 and len(page["items"]) == 1


def test_reference_deactivation_keeps_history(admin):
    r = admin.post("/api/reference/items", json={"category": "entity", "name_ar": "جهة تجريبية"})
    assert r.status_code == 201, r.text
    item = r.json()
    s = create(admin)
    r = admin.put(f"/api/scenarios/{s['id']}/administrative", json={"version": 0, "beneficiary_entity_id": item["id"]})
    assert r.status_code == 200
    r = admin.put(f"/api/reference/items/{item['id']}", json={**{k: item[k] for k in ("name_ar", "sort_order")},
                                                              "is_active": False, "version": item["version"]})
    assert r.status_code == 200, r.text
    assert item["id"] not in [o["id"] for o in opts(admin, "entity")["entity"]]
    card = admin.get(f"/api/scenarios/{s['id']}").json()
    assert card["refs"][item["id"]] == {"name_ar": "جهة تجريبية", "code": item["code"], "is_active": False}
    # Unchanged inactive value can be re-saved, but cannot be newly chosen elsewhere.
    v = card["sections"]["administrative"]["version"]
    assert admin.put(f"/api/scenarios/{s['id']}/administrative",
                     json={"version": v, "beneficiary_entity_id": item["id"], "owner_name": "س"}).status_code == 200
    other = create(admin, "آخر")
    r = admin.put(f"/api/scenarios/{other['id']}/administrative", json={"version": 0, "requesting_entity_id": item["id"]})
    assert r.status_code == 422
    assert admin.post("/api/reference/items", json={"category": "entity", "name_ar": "جهة تجريبية"}).status_code == 409


def test_reference_management_requires_permission(make_user):
    h = make_user("head.ref", ["section_head"])
    assert h.get("/api/reference/categories").status_code == 200
    assert h.get("/api/reference/items", params={"category": "entity"}).status_code == 403
    assert h.post("/api/reference/items", json={"category": "entity", "name_ar": "س"}).status_code == 403


def test_departments_hierarchy(admin):
    r = admin.post("/api/departments", json={"name_ar": "قطاع", "level_code": "sector"})
    assert r.status_code == 201
    sector = r.json()
    assert admin.post("/api/departments", json={"name_ar": "قسم", "level_code": "section", "parent_id": sector["id"]}).status_code == 422
    r = admin.post("/api/departments", json={"name_ar": "إدارة", "level_code": "department", "parent_id": sector["id"]})
    assert r.status_code == 201


def test_usage_records_and_summary(admin):
    s = create(admin)
    card = admin.get(f"/api/scenarios/{s['id']}").json()
    assert card["usage_summary"]["sessions_total"] is None  # not measured, not zero
    r = admin.post(f"/api/scenarios/{s['id']}/usage-records", json={
        "record_type": "monthly", "period_start": "2026-01-01", "period_end": "2026-01-31",
        "sessions_count": 4, "trainees_count": 40, "training_hours": 8})
    assert r.status_code == 201, r.text
    rec = r.json()["record"]
    r = admin.post(f"/api/scenarios/{s['id']}/usage-records", json={
        "record_type": "session", "period_start": "2026-02-10", "sessions_count": 1, "trainees_count": 12,
        "training_hours": 2})
    summary = r.json()["summary"]
    assert summary["sessions_total"] == 5 and summary["trainees_total"] == 52
    assert summary["hours_total"] == 10 and summary["avg_session_hours"] == 2 and summary["last_used"] == "2026-02-10"
    assert admin.post(f"/api/scenarios/{s['id']}/usage-records", json={
        "record_type": "monthly", "period_start": "2026-03-01"}).status_code == 422
    r = admin.post(f"/api/scenarios/{s['id']}/usage-records/{rec['id']}/archive", json={"version": rec["version"]})
    assert r.status_code == 200 and r.json()["summary"]["sessions_total"] == 1


def test_impact_records(admin):
    s = create(admin)
    r = admin.post(f"/api/scenarios/{s['id']}/impact-records", json={
        "record_kind": "outcome", "impact_area": "time_saving", "description": "تقليل زمن الاستجابة",
        "evidence": "تقرير قياس الأداء", "value_amount": 15, "value_unit": "%"})
    assert r.status_code == 201, r.text
    rec = r.json()
    r = admin.put(f"/api/scenarios/{s['id']}/impact-records/{rec['id']}", json={
        "record_kind": "outcome", "impact_area": "time_saving", "description": "تقليل زمن الاستجابة",
        "evidence": "تقرير محدث", "version": rec["version"]})
    assert r.status_code == 200
    assert len(admin.get(f"/api/scenarios/{s['id']}").json()["impact_records"]) == 1


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.4\n%test\n"


@pytest.fixture
def scen(admin):
    return create(admin)


def test_attachment_upload_and_download(admin, scen):
    doc_type = opts(admin, "document_type")["document_type"][0]["id"]
    r = admin.post(f"/api/scenarios/{scen['id']}/attachments", files={"file": ("دليل المدرب.pdf", PDF, "application/pdf")},
                   data={"document_type_id": doc_type, "description": "دليل"})
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["size_bytes"] == len(PDF) and a["extension"] == "pdf"
    d = admin.get(f"/api/attachments/{a['id']}/download")
    assert d.status_code == 200 and d.content == PDF
    assert d.headers["content-disposition"].startswith("attachment;")
    assert d.headers["x-content-type-options"] == "nosniff"
    r = admin.post(f"/api/scenarios/{scen['id']}/attachments", files={"file": ("cover.png", PNG, "image/png")},
                   data={"is_cover": "true"})
    assert r.status_code == 201
    assert admin.get(f"/api/attachments/{r.json()['id']}/download", params={"inline": 1}).headers[
        "content-disposition"].startswith("inline;")
    card = admin.get(f"/api/scenarios/{scen['id']}").json()
    assert card["attachments_count"] == 2 and card["cover_attachment_id"] == r.json()["id"]
    lib = admin.get("/api/documents", params={"q": "دليل"}).json()
    assert lib["total"] == 1 and lib["items"][0]["scenario_reference_no"] == scen["reference_no"]
    assert admin.post(f"/api/attachments/{a['id']}/archive").status_code == 200
    assert admin.get(f"/api/attachments/{a['id']}/download").status_code == 404


def test_attachment_rejections(admin, scen, client):
    url = f"/api/scenarios/{scen['id']}/attachments"
    assert admin.post(url, files={"file": ("x.exe", b"MZ....", "application/octet-stream")}).status_code == 422
    assert admin.post(url, files={"file": ("fake.pdf", b"not a pdf", "application/pdf")}).status_code == 422
    assert admin.post(url, files={"file": ("doc.pdf", PDF, "application/pdf")}, data={"is_cover": "true"}).status_code == 422
    big = b"%PDF-" + b"0" * (1024 * 1024 + 10)
    assert admin.post(url, files={"file": ("big.pdf", big, "application/pdf")}).status_code == 413
    assert admin.post(url, files={"file": ("e.txt", b"", "text/plain")}).status_code == 422
    ok = admin.post(url, files={"file": ("notes.txt", "ملاحظات".encode(), "text/plain")})
    assert ok.status_code == 201
    assert client.get(f"/api/attachments/{ok.json()['id']}/download").status_code == 401


def test_attachment_permissions(admin, scen, make_user):
    viewer = make_user("viewer.att", ["viewer"])
    r = admin.post(f"/api/scenarios/{scen['id']}/attachments", files={"file": ("a.pdf", PDF, "application/pdf")})
    aid = r.json()["id"]
    assert viewer.get(f"/api/attachments/{aid}/download").status_code == 200
    assert viewer.post(f"/api/scenarios/{scen['id']}/attachments",
                       files={"file": ("b.pdf", PDF, "application/pdf")}).status_code == 403
    assert viewer.post(f"/api/attachments/{aid}/archive").status_code == 403
    prog = make_user("prog.att", ["programmer"])
    assert prog.get(f"/api/attachments/{aid}/download").status_code == 404  # not assigned


def test_demo_scenarios_seed_and_remove(db, admin):
    from app.services.demo import remove_demo, seed_demo
    seed_demo(db)
    page = admin.get("/api/scenarios", params={"page_size": 100}).json()
    assert page["total"] == 20 and all(i["is_demo"] and i["reference_no"].startswith("DEMO-SC-") for i in page["items"])
    real = create(admin, "سيناريو حقيقي")
    assert real["reference_no"].endswith("-0001")  # demo data never consumes real reference numbers
    sid = next(i["id"] for i in page["items"] if i["name_ar"].endswith("إخلاء مبنى إداري عند الطوارئ"))
    card = admin.get(f"/api/scenarios/{sid}").json()
    assert card["usage_summary"]["sessions_total"] and card["sections"]["technical"]["version"] == 1
    seed_demo(db)  # idempotent
    assert admin.get("/api/scenarios").json()["total"] == 21
    from app.models.workflow import Assignment
    from sqlalchemy import func, select
    assert db.scalar(select(func.count()).select_from(Assignment).where(Assignment.is_demo.is_(True))) > 20
    evs = admin.get("/api/evaluations", params={"state": "approved", "page_size": 100}).json()
    assert evs["total"] == 12 and all(i["evaluation_no"].startswith("DEMO-EVL-") for i in evs["items"])
    assert admin.get("/api/evaluations", params={"state": "draft"}).json()["total"] == 3
    assert admin.get("/api/improvements/opportunities").json()["counts"]["all"] > 12
    assert admin.get("/api/improvements/recommendations").json()["total"] == 12
    real_ev = admin.post(f"/api/scenarios/{real['id']}/evaluations", json={}).json()
    assert real_ev["evaluation_no"].endswith("-0001")  # demo evaluations use their own counter
    result = remove_demo(db)
    assert result["scenarios"] == 20 and result["assignments"] > 20
    assert result["evaluations"] == 15 and result["opportunities"] > 12 and result["recommendations"] == 12
    assert admin.get("/api/improvements/opportunities").json()["counts"]["all"] == 0
    items = admin.get("/api/scenarios").json()["items"]
    assert [i["name_ar"] for i in items] == ["سيناريو حقيقي"]
