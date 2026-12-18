"""2.0.0 batch 5: request pipeline dashboard, six process KPIs, six process reports, process notifications and the
decision-alert setting. Every value is checked against data created through the API (no invented values)."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.models.system import Notification
from app.services import kpis, reports
from app.services.workflow import run_due_notifications
from tests.test_changes import approved_change, close_cr, inventory, q
from tests.test_development import (  # noqa: F401
    add_phase, approved_request, close, department, handover, meeting, mid_of, test_phase, upload,
)
from tests.test_lifecycle import act, card, entity, new_request, requesting_entity, set_sod  # noqa: F401

NEW = ("request_decision_days", "approval_handover_days", "phases_on_time", "acceptance_first_pass",
       "change_close_minor", "change_close_major")
TODAY = datetime.now(ZoneInfo("Asia/Dubai")).date()


def _kpis(c):
    return {x["code"]: (x["numerator"], x["denominator"], x["value"]) for x in c.get("/api/kpis").json()["items"]}


def _d(n):
    return (TODAY + timedelta(days=n)).isoformat()


def _request_dated(c, name, days_ago, study=True):
    sid = new_request(c, name)
    if study:
        act(c, sid, "start_study")
    v = card(c, sid)["lifecycle"]["request"]["version"]
    r = c.put(f"/api/scenarios/{sid}/request", json={"version": v, "request_date": _d(-days_ago)})
    assert r.status_code == 200, r.text
    return sid


def _developed(c):
    """Approved request (10 days to decide), two phases (one on time, one overdue), acceptance failed then passed."""
    set_sod(c, "off")
    sid = _request_dated(c, "طلب مكتمل", 10)
    act(c, sid, "approve")
    d = add_phase(c, sid, "التصميم", planned_end=_d(-3), actual_end=_d(-4))
    d = add_phase(c, sid, "البرمجة", planned_end=_d(-5))
    assert card(c, sid)["lifecycle"]["stage"] == "in_development"
    test_phase(c, sid, d["phases"][0])
    return sid, d


def _accept(c, sid, result):
    d = meeting(c, sid, "acceptance_test", entity_rep_name="ممثل الجهة")
    return close(c, sid, mid_of(d, "acceptance_test"), result=result, minutes_att_id=upload(c, sid))


# ------------------------------------------------------------------ KPIs
def test_process_kpis_added_to_catalog_and_not_measured_without_data(admin):
    items = admin.get("/api/kpis").json()["items"]
    assert len(items) == 20 and [x["code"] for x in items][-6:] == list(NEW)
    k = _kpis(admin)
    for code in NEW:
        assert k[code] == (0, 0, None)  # "لم يتم القياس", never zero
    new = {x["code"]: x for x in items if x["code"] in NEW}
    assert new["request_decision_days"]["unit"] == "days" and new["phases_on_time"]["unit"] == "percent"
    assert all(new[c]["formula"] and new[c]["target"] is not None for c in NEW)
    assert len(kpis.DEFINITIONS) == 20 and set(kpis.PROCESS_KPIS) == set(NEW)


def test_process_kpis_computed_from_lifecycle_data(admin):
    # an inventory baseline: the 14 registry KPIs must not move with requests / development records
    assert admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "قائم"}).status_code == 201
    base = {k: v for k, v in _kpis(admin).items() if k not in NEW}
    sid, d = _developed(admin)
    _request_dated(admin, "طلب ينتظر", 3)  # not decided: not counted
    k = _kpis(admin)
    assert k["request_decision_days"] == (10, 1, 10.0)
    assert k["phases_on_time"] == (1, 2, 50.0)  # 1 on time; the overdue untested phase is due and late
    assert k["acceptance_first_pass"] == (0, 0, None) and k["approval_handover_days"] == (0, 0, None)
    # late test of the second phase, first acceptance fails, second passes, handover
    test_phase(admin, sid, d["phases"][1])  # tested today: late
    _accept(admin, sid, "rejected")
    _accept(admin, sid, "accepted")
    handover(admin, sid, handover_date=_d(20))
    k = _kpis(admin)
    assert k["phases_on_time"] == (1, 2, 50.0)
    assert k["acceptance_first_pass"] == (0, 1, 0.0)
    assert k["approval_handover_days"] == (20, 1, 20.0)
    # change requests: closed minor change (same day = 0 days); major not measured
    inv = inventory(admin, "قائم للتعديل")
    cr = approved_change(admin, inv, "minor")
    r = admin.post(f"/api/scenarios/{inv}/plan/phases", params=q(cr), json={"name": "تعديل"})
    ph = r.json()["phases"][0]
    assert admin.post(f"/api/scenarios/{inv}/plan/phases/{ph['id']}/test", params=q(cr),
                      json={"version": ph["version"], "test_result": "pass"}).status_code == 200
    close_cr(admin, inv, cr)
    k = _kpis(admin)
    assert k["change_close_minor"] == (0, 1, 0.0) and k["change_close_major"] == (0, 0, None)
    # the 14 registry KPIs: only the scenarios that entered the registry count (unchanged definitions)
    assert set(base) == set(k) - set(NEW)
    # recording a period stores all 20
    r = admin.post("/api/kpis/records", json={"period_start": _d(-30), "period_end": _d(0)})
    assert r.status_code == 201 and r.json()["saved"] == 20


# ------------------------------------------------------------------ dashboard
def test_pipeline_dashboard_counts_real_data(admin):
    d = admin.get("/api/dashboard").json()
    p = d["pipeline"]
    assert [s["key"] for s in p["stages"]][:3] == ["new_request", "under_study", "approved_for_execution"]
    assert all(s["value"] == 0 for s in p["stages"]) and p["awaiting_decision"]["count"] == 0
    assert p["overdue_phases"]["count"] == 0 and p["open_changes"]["count"] == 0 and p["by_entity"] == []
    sid, _ = _developed(admin)
    a = _request_dated(admin, "طلب قديم", 12)
    _request_dated(admin, "طلب حديث", 2, study=False)
    inv = inventory(admin, "قائم")
    approved_change(admin, inv, "major")
    p = admin.get("/api/dashboard").json()["pipeline"]
    st = {s["key"]: s["value"] for s in p["stages"]}
    assert st["new_request"] == 1 and st["under_study"] == 1 and st["in_development"] == 1 and st["in_service"] == 1
    aw = p["awaiting_decision"]
    assert aw["count"] == 2 and aw["alert_days"] == 7 and aw["over_alert"] == 1
    assert aw["items"][0]["id"] == a and aw["items"][0]["waiting_days"] == 12
    ov = p["overdue_phases"]
    assert ov["count"] == 1 and ov["items"][0]["phase"] == "البرمجة" and ov["items"][0]["days_late"] == 5
    assert ov["items"][0]["context"] == "التطوير الأول" and ov["items"][0]["scenario_id"] == sid
    oc = p["open_changes"]
    assert oc["count"] == 1 and oc["by_status"] == [{"key": "approved", "label": "معتمد للتنفيذ", "value": 1}]
    assert oc["by_size"] == [{"key": "major", "label": "جوهري", "value": 1}]
    assert p["by_entity"] == [{"label": "الجهة الطالبة التجريبية", "value": 3}]
    full = admin.get("/api/dashboard/pipeline").json()
    assert full["awaiting_decision"]["count"] == 2 and full["scope"] == "all"
    # registry cards still exclude requests (only the approved request + inventory card count)
    assert admin.get("/api/dashboard").json()["count"] == 2


def test_pipeline_respects_visibility_and_permissions(admin, make_user):
    _request_dated(admin, "طلب", 2)
    viewer = make_user("prog1", ["programmer"])  # assigned scope only
    r = viewer.get("/api/dashboard/pipeline")
    if r.status_code == 200:
        assert r.json()["awaiting_decision"]["count"] == 0 and r.json()["scope"] == "assigned"
    else:
        assert r.status_code == 403


# ------------------------------------------------------------------ reports
def test_process_reports_catalog_view_and_export(admin):
    cat = admin.get("/api/reports").json()["items"]
    assert len(cat) == 29 and len(reports.CATALOG) == 29
    proc = [x["code"] for x in cat if x["process"]]
    assert proc == ["request_register", "development_progress", "acceptance_handover", "change_register",
                    "self_approvals", "entity_status"]
    for code in proc:  # empty database: no rows, no invented values
        r = admin.get(f"/api/reports/{code}")
        assert r.status_code == 200 and r.json()["count"] == 0, (code, r.text)
    sid, d = _developed(admin)
    test_phase(admin, sid, d["phases"][1])
    _accept(admin, sid, "rejected")
    _accept(admin, sid, "accepted_with_notes")
    handover(admin, sid)
    _request_dated(admin, "طلب ينتظر", 4)
    inv = inventory(admin, "قائم")
    approved_change(admin, inv, "minor")

    rep = admin.get("/api/reports/request_register").json()
    assert rep["count"] == 2
    row = next(x for x in rep["rows"] if x["name_ar"] == "طلب مكتمل")
    assert row["stage"] == "في الخدمة" and row["decision_days"] == 10 and row["self_approved"] == "نعم"
    waiting = next(x for x in rep["rows"] if x["name_ar"] == "طلب ينتظر")
    assert waiting["waiting_days"] == 4 and waiting["decision"] == "غير متوفر"
    rep = admin.get("/api/reports/request_register", params={"stage": "under_study"}).json()
    assert rep["count"] == 1 and {"label": "المرحلة", "value": "قيد الدراسة"} in rep["filters"]
    rep = admin.get("/api/reports/request_register", params={"requesting_id": entity()}).json()
    assert rep["count"] == 2 and rep["filters"][0]["value"] == "الجهة الطالبة التجريبية"

    rep = admin.get("/api/reports/development_progress").json()
    row = next(x for x in rep["rows"] if x["name_ar"] == "طلب مكتمل")
    assert (row["phases"], row["passed"], row["overdue"]) == (2, 2, 0)
    assert row["meetings"] == 2 and row["acceptance"] == "معتمد بملاحظات" and row["handover"] == "2027-03-01"
    assert any(x["context"].startswith("CHG-") for x in rep["rows"])

    rep = admin.get("/api/reports/acceptance_handover").json()
    attempts = [(x["attempt"], x["result"]) for x in rep["rows"]]
    assert attempts == [(1, "غير معتمد"), (2, "معتمد بملاحظات")]
    assert rep["rows"][1]["handover_date"] == "2027-03-01" and rep["rows"][1]["minutes"] == "نعم"
    assert {"label": "النجاح من المرة الأولى", "value": "0٪"} in rep["summary"]

    rep = admin.get("/api/reports/change_register").json()
    assert rep["count"] == 1 and rep["rows"][0]["size"] == "بسيط" and rep["rows"][0]["status"] == "معتمد للتنفيذ"
    assert rep["rows"][0]["close_days"] == "غير متوفر"

    rep = admin.get("/api/reports/self_approvals").json()
    kinds = sorted(x["kind"] for x in rep["rows"])
    assert kinds == ["طلب تصميم", "طلب تعديل"]  # admin registered and approved both (SoD off)

    rep = admin.get("/api/reports/entity_status", params={"requesting_id": entity()}).json()
    steps = {x["name_ar"]: (x["next_step"], x["who"]) for x in rep["rows"]}
    assert steps["طلب ينتظر"] == ("قرار الطلب", "القسم")
    assert steps["طلب مكتمل"][0].startswith("لا يوجد")
    chg = next(x for x in rep["rows"] if x["kind"] == "طلب تعديل")
    assert chg["entity"] == "الجهة الطالبة التجريبية" and chg["number"].startswith("CHG-")

    for code in proc:
        r = admin.get(f"/api/reports/{code}/export", params={"fmt": "xlsx"})
        assert r.status_code == 200 and r.content[:2] == b"PK", code
    r = admin.get("/api/reports/entity_status/export", params={"fmt": "csv", "requesting_id": entity()})
    assert r.status_code == 200 and "الجهة الطالبة".encode() in r.content
    assert admin.post("/api/reports/entity_status/print-log").status_code == 204
    assert admin.get("/api/reports/request_register", params={"stage": "bogus"}).status_code == 422


def test_entity_status_waits_for_entity_on_srs_and_acceptance(admin):
    sid = approved_request(admin, "طلب بوثيقة")
    r = admin.post(f"/api/scenarios/{sid}/srs", json={})
    assert r.status_code == 201, r.text
    rows = admin.get("/api/reports/entity_status").json()["rows"]
    row = next(x for x in rows if x["name_ar"] == "طلب بوثيقة")
    assert row["who"] == "الجهة الطالبة" and "وثيقة المتطلبات" in row["next_step"]


# ------------------------------------------------------------------ notifications and setting
def test_process_notifications_once_and_decision_alert_setting(admin, make_user, db):
    head = make_user("head1", ["section_head"], login=False)
    r = admin.get("/api/settings/workflow").json()
    assert r["decision_alert_days"] == 7
    assert admin.put("/api/settings/workflow", json={"mode": "off", "decision_alert_days": 0}).status_code == 422
    r = admin.put("/api/settings/workflow", json={"mode": "off", "decision_alert_days": 10})
    assert r.status_code == 200 and r.json()["decision_alert_days"] == 10
    _request_dated(admin, "طلب 9 أيام", 9)
    old = _request_dated(admin, "طلب 11 يوما", 11)
    sid, d = _developed(admin)  # one overdue phase

    def notes(kind):
        return list(db.scalars(select(Notification).where(Notification.type_code == kind)))

    res = run_due_notifications(db, force=True)
    assert res["request_awaiting_decision"] == 1 and res["phase_overdue"] == 1
    aw = notes("request_awaiting_decision")
    assert {n.entity_id for n in aw} == {old} and str(head["id"]) in {str(n.user_id) for n in aw}
    assert notes("phase_overdue") and notes("phase_overdue")[0].entity_id == d["phases"][1]["id"]
    res = run_due_notifications(db, force=True)  # sent once
    assert res["request_awaiting_decision"] == 0 and res["phase_overdue"] == 0
    # acceptance result: the head of section is told (not the recorder)
    _accept(admin, sid, "rejected")
    acc = notes("acceptance_result")
    assert [str(n.user_id) for n in acc] == [str(head["id"])] and "غير معتمد" in acc[0].title
