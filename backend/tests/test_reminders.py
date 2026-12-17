"""2.0.0 reminders across all stages (in-app notifications) and the "My calendar" endpoint.

Each rule: trigger (and a below-threshold case), de-duplication (second run sends nothing) and recipients
(the right users; viewers and users who cannot see the scenario never). Plus the threshold settings, the deferral
review date and migration 0011 up / down."""
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from alembic import command
from alembic.config import Config
from sqlalchemy import select, text

from app.core.database import get_engine
from app.models.system import Notification
from app.services.workflow import run_due_notifications
from tests.test_changes import act as cr_act
from tests.test_changes import inventory, q, register, study
from tests.test_development import (  # noqa: F401
    add_phase, approved_request, close, department, dev, handover, meeting, mid_of, test_phase, upload,
)
from tests.test_lifecycle import act, card, new_request, requesting_entity, set_sod  # noqa: F401
from tests.test_srs import new_version, req_meeting

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.now(ZoneInfo("Asia/Dubai")).date()


def _d(n):
    return (TODAY + timedelta(days=n)).isoformat()


def sql(stmt, **params):
    with get_engine().begin() as conn:
        conn.execute(text(stmt), params)


def run(db):
    db.expire_all()
    return run_due_notifications(db, force=True)


def notes(db, kind):
    db.expire_all()
    return list(db.scalars(select(Notification).where(Notification.type_code == kind)))


def to(db, kind):
    return {str(n.user_id) for n in notes(db, kind)}


def admin_db_scalars(model):
    from app.core.database import get_session_factory
    s = get_session_factory()()
    try:
        return list(s.scalars(select(model)))
    finally:
        s.close()


def admin_id(admin):
    return admin.get("/api/auth/me").json()["id"]


def people(admin, make_user):
    """head (view_all + approvals), employee (assigned / own cards only), viewer (read-only) and an outsider
    employee who cannot see the test scenarios."""
    head = make_user("head.r", ["section_head"])
    emp = make_user("emp.r", ["employee"])
    viewer = make_user("viewer.r", ["viewer"])
    other = make_user("other.r", ["employee"], login=False)
    return head, emp, viewer, other


def uid(c):
    return str(c.user["id"]) if hasattr(c, "user") else str(c["id"])


# ------------------------------------------------------------------ settings
def test_threshold_settings_defaults_save_and_validation(admin):
    r = admin.get("/api/settings/workflow").json()
    rem = {x["key"]: x for x in r["reminders"]}
    assert rem["reminder_study_start_days"]["value"] == 3 and rem["reminder_usage_gap_days"]["default"] == 90
    assert len(rem) == 9 and all(x["label_ar"] and x["label_en"] for x in rem.values())
    r = admin.put("/api/settings/workflow", json={"mode": "warn", "reminders": {"reminder_srs_stale_days": 20}})
    assert r.status_code == 200 and {x["key"]: x["value"] for x in r.json()["reminders"]}["reminder_srs_stale_days"] == 20
    assert admin.put("/api/settings/workflow", json={"mode": "warn", "reminders": {"bogus": 3}}).status_code == 422
    assert admin.put("/api/settings/workflow", json={"mode": "warn", "reminders": {"reminder_meeting_before_days": 0}}).status_code == 422
    from app.models.system import AuditLog
    logs = list(admin_db_scalars(AuditLog))
    assert any("reminder_srs_stale_days" in str(x.changes) for x in logs if x.action == "settings_change")


# ------------------------------------------------------------------ 1-3 design requests
def test_request_study_not_started(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    sid = new_request(emp, "طلب لم يدرس")
    young = new_request(emp, "طلب حديث")
    for s, n in ((sid, 4), (young, 1)):
        v = card(emp, s)["lifecycle"]["request"]["version"]
        assert emp.put(f"/api/scenarios/{s}/request", json={"version": v, "request_date": _d(-n)}).status_code == 200
    assert run(db)["request_study_not_started"] == 1
    got = notes(db, "request_study_not_started")
    assert {n.entity_id for n in got} == {sid}
    assert {uid(emp), uid(head), admin_id(admin)} <= to(db, "request_study_not_started")
    assert not {uid(viewer), uid(other)} & to(db, "request_study_not_started")
    assert run(db)["request_study_not_started"] == 0  # once
    # threshold is a setting
    admin.put("/api/settings/workflow", json={"mode": "warn", "reminders": {"reminder_study_start_days": 10}})
    sid2 = new_request(emp, "طلب ثالث")
    v = card(emp, sid2)["lifecycle"]["request"]["version"]
    emp.put(f"/api/scenarios/{sid2}/request", json={"version": v, "request_date": _d(-5)})
    assert run(db)["request_study_not_started"] == 0


def test_desired_date_approaching(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    sid = new_request(emp, "طلب بتاريخ مرغوب")
    far = new_request(emp, "طلب بعيد")
    for s, n in ((sid, 5), (far, 20)):
        v = card(emp, s)["lifecycle"]["request"]["version"]
        assert emp.put(f"/api/scenarios/{s}/request", json={"version": v, "desired_date": _d(n)}).status_code == 200
    assert run(db)["request_desired_date"] == 1
    assert notes(db, "request_desired_date")[0].entity_id == f"{sid}:{_d(5)}"
    r = to(db, "request_desired_date")
    assert {uid(emp), uid(head)} <= r and not {uid(viewer), uid(other)} & r
    assert run(db)["request_desired_date"] == 0
    v = card(emp, sid)["lifecycle"]["request"]["version"]
    emp.put(f"/api/scenarios/{sid}/request", json={"version": v, "desired_date": _d(6)})
    assert run(db)["request_desired_date"] == 1  # a new desired date is a new item


def test_deferral_review_date(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    set_sod(admin, "off")
    sid = new_request(emp, "طلب مؤجل")
    act(admin, sid, "start_study")
    assert act(admin, sid, "defer", 422, reason="لاحقا", review_date=_d(0))["error"]["code"] == "invalid_review_date"
    assert act(admin, sid, "reject", 422, reason="x", review_date=_d(3))["error"]["code"] == "review_date_defer_only"
    act(admin, sid, "defer", reason="لاحقا", review_date=_d(3))
    assert card(admin, sid)["lifecycle"]["request"]["review_date"] == _d(3)
    assert run(db)["request_deferral_review"] == 0
    sql("UPDATE scenario_requests SET review_date = :d WHERE scenario_id = :i", d=TODAY, i=sid)
    assert run(db)["request_deferral_review"] == 1
    r = to(db, "request_deferral_review")
    assert {uid(head), uid(emp)} <= r and not {uid(viewer), uid(other)} & r
    assert run(db)["request_deferral_review"] == 0
    act(admin, sid, "resume")
    assert card(admin, sid)["lifecycle"]["request"]["review_date"] is None


# ------------------------------------------------------------------ 4-6 meetings
def test_meeting_upcoming_and_not_closed(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    sid = approved_request(admin)
    meeting(admin, sid, "developers", meeting_date=_d(1), attendees="مستخدم head.r، ممثل الجهة")
    meeting(admin, sid, "request", meeting_date=_d(5))
    meeting(admin, sid, "other", meeting_date=_d(-4))
    meeting(admin, sid, "other", meeting_date=_d(-1), subject="حديث")
    res = run(db)
    assert res["meeting_upcoming"] == 1 and res["meeting_not_closed"] == 1
    up = to(db, "meeting_upcoming")
    assert up == {admin_id(admin), uid(head)}  # author + attendee named in the text; nobody else
    nc = to(db, "meeting_not_closed")
    assert admin_id(admin) in nc and uid(head) in nc and not {uid(viewer), uid(other), uid(emp)} & nc
    res = run(db)
    assert res["meeting_upcoming"] == 0 and res["meeting_not_closed"] == 0


def test_requirements_meeting_closed_tells_srs_approvers(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    sid = approved_request(admin)
    new_version(admin, sid)
    req_meeting(admin, sid)
    r = to(db, "srs_ready_for_approval")
    assert uid(head) in r and admin_id(admin) not in r  # the closer is not told
    assert not {uid(viewer), uid(other), uid(emp)} & r  # emp holds srs.approve but cannot see the card


# ------------------------------------------------------------------ 7-9 phases
def test_phase_ending_soon_awaiting_test_and_failed(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    sid = approved_request(admin)
    add_phase(admin, sid, "قريبة", planned_end=_d(2), responsible_id=uid(head))
    add_phase(admin, sid, "بعيدة", planned_end=_d(9), responsible_id=uid(head))
    d = add_phase(admin, sid, "منتهية", planned_end=_d(-1), responsible_id=uid(head))
    res = run(db)
    assert res["phase_ending_soon"] == 1 and res["phase_awaiting_test"] == 1
    assert to(db, "phase_ending_soon") == {uid(head), admin_id(admin)}  # responsible + plan author
    aw = to(db, "phase_awaiting_test")
    assert admin_id(admin) in aw and uid(head) not in aw  # testers, never the phase's responsible
    assert not {uid(viewer), uid(other)} & aw
    res = run(db)
    assert res["phase_ending_soon"] == 0 and res["phase_awaiting_test"] == 0
    ph = next(p for p in d["phases"] if p["name"] == "منتهية")
    test_phase(admin, sid, ph, test_result="fail", test_notes="أخطاء في المشهد")
    failed = notes(db, "phase_test_failed")
    assert [str(n.user_id) for n in failed] == [uid(head)] and failed[0].entity_id == ph["id"]


# ------------------------------------------------------------------ 10-11 SRS
def test_srs_stale_draft_and_approved_notice(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    prog = make_user("prog.r", ["programmer"])
    sid = approved_request(admin)
    assert admin.post("/api/assignments", json={"scenario_id": sid, "assignee_id": uid(prog),
                                                "sections": ["technical"]}).status_code == 201
    add_phase(admin, sid, "تنفيذ", responsible_id=uid(head))
    v = new_version(admin, sid)
    assert run(db)["srs_draft_stale"] == 0
    old = datetime.now(ZoneInfo("UTC")) - timedelta(days=15)
    sql("UPDATE srs_documents SET created_at = :o, updated_at = :o", o=old)
    assert run(db)["srs_draft_stale"] == 1
    assert to(db, "srs_draft_stale") == {admin_id(admin)}
    assert run(db)["srs_draft_stale"] == 0
    mtg = req_meeting(admin, sid)
    vid = v["created_id"]
    doc = admin.get(f"/api/scenarios/{sid}/srs/{vid}").json()
    r = admin.post(f"/api/scenarios/{sid}/srs/{vid}/approve", json={"version": doc["version"], "meeting_id": mtg})
    assert r.status_code == 200, r.text
    assert to(db, "srs_approved") == {uid(prog), uid(head)}  # assigned programmer + phase responsible


# ------------------------------------------------------------------ 12-13 acceptance, handover
def test_handover_pending_and_done(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    set_sod(admin, "off")
    sid = new_request(emp, "طلب للتسليم")
    act(admin, sid, "start_study")
    act(head, sid, "approve")
    add_phase(admin, sid, "تنفيذ", responsible_id=uid(head))
    d = meeting(admin, sid, "acceptance_test", entity_rep_name="ممثل")
    close(admin, sid, mid_of(d, "acceptance_test"), result="accepted", minutes_att_id=upload(admin, sid))
    assert run(db)["handover_pending"] == 0
    sql("UPDATE scenario_meetings SET closed_at = closed_at - interval '8 days', meeting_date = :d", d=TODAY - timedelta(days=8))
    assert run(db)["handover_pending"] == 1
    hp = to(db, "handover_pending")
    assert {admin_id(admin), uid(head)} <= hp and not {uid(viewer), uid(other)} & hp
    assert run(db)["handover_pending"] == 0
    handover(admin, sid)
    done = to(db, "handover_done")
    assert done == {uid(emp), uid(head)}  # registrar + approver/responsible, not the recorder (admin)


# ------------------------------------------------------------------ 14 change requests
def test_change_waiting_and_major_missing_close_condition(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    set_sod(admin, "off")
    sid = inventory(admin)
    cr = register(admin, sid)
    assert run(db)["change_waiting"] == 0
    back = "UPDATE change_req_history SET occurred_at = occurred_at - interval '8 days'"
    sql(back)
    assert run(db)["change_waiting"] == 1
    assert notes(db, "change_waiting")[0].entity_id == f"{cr['id']}:proposed"
    w = to(db, "change_waiting")
    assert {admin_id(admin), uid(head)} <= w and not {uid(viewer), uid(other)} & w
    assert run(db)["change_waiting"] == 0
    study(admin, sid, cr, "major")
    sql(back)
    assert run(db)["change_waiting"] == 1  # now waiting for the decision: a new item
    cr_act(admin, sid, cr, "approve")
    r = admin.post(f"/api/scenarios/{sid}/plan/phases", params=q(cr), json={"name": "تحديث"})
    assert r.status_code == 201, r.text
    ph = r.json()["phases"][0]
    assert run(db)["change_close_missing"] == 0  # phase not tested yet
    r = admin.post(f"/api/scenarios/{sid}/plan/phases/{ph['id']}/test", params=q(cr),
                   json={"version": ph["version"], "test_result": "pass"})
    assert r.status_code == 200, r.text
    assert run(db)["change_close_missing"] == 1
    n = notes(db, "change_close_missing")
    assert len({x.entity_id for x in n}) == 1 and "وثيقة المتطلبات" in n[0].body and "اختبار قبول" in n[0].body
    assert run(db)["change_close_missing"] == 0


# ------------------------------------------------------------------ 15 usage
def test_in_service_without_usage(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    sid = inventory(admin, "قائم بلا استخدام")
    used = inventory(admin, "قائم مستخدم")
    sql("UPDATE scenarios SET created_at = created_at - interval '100 days'")
    sql("UPDATE scenario_stage_history SET occurred_at = occurred_at - interval '100 days'")
    r = admin.post(f"/api/scenarios/{used}/usage-records", json={"record_type": "monthly", "period_start": _d(-30),
                                                                   "period_end": _d(-1), "runs_count": 3})
    assert r.status_code == 201, r.text
    assert run(db)["usage_missing"] == 1
    n = notes(db, "usage_missing")
    assert {x.entity_id.split(":")[0] for x in n} == {sid}
    u = to(db, "usage_missing")
    assert {admin_id(admin), uid(head)} <= u and not {uid(viewer), uid(other)} & u
    assert run(db)["usage_missing"] == 0


# ------------------------------------------------------------------ calendar
def test_calendar_scoping_and_items(admin, make_user, db):
    head, emp, viewer, other = people(admin, make_user)
    other_c = make_user("other2.r", ["employee"])
    set_sod(admin, "off")
    mine = new_request(emp, "طلب الموظف")
    v = card(emp, mine)["lifecycle"]["request"]["version"]
    emp.put(f"/api/scenarios/{mine}/request", json={"version": v, "desired_date": _d(3)})
    sid = approved_request(admin, "طلب الإدارة")
    meeting(admin, sid, "developers", meeting_date=_d(2))
    add_phase(admin, sid, "مرحلة", planned_end=_d(4), responsible_id=uid(head))
    assert admin.post("/api/assignments", json={"scenario_id": sid, "assignee_id": uid(other_c), "sections": ["administrative"],
                                                "due_date": _d(5)}).status_code == 201
    params = {"date_from": _d(0), "date_to": _d(10)}

    def kinds(c, **extra):
        r = c.get("/api/calendar", params={**params, **extra})
        assert r.status_code == 200, r.text
        return sorted((x["kind"], x["scenario_name"]) for x in r.json()["items"])

    assert kinds(admin) == [("assignment_due", "طلب الإدارة"), ("desired_date", "طلب الموظف"),
                            ("meeting", "طلب الإدارة"), ("phase_end", "طلب الإدارة")]
    assert kinds(emp) == [("desired_date", "طلب الموظف")]  # own card only
    assert kinds(other_c) == [("assignment_due", "طلب الإدارة"), ("meeting", "طلب الإدارة"), ("phase_end", "طلب الإدارة")]
    assert ("assignment_due", "طلب الإدارة") not in kinds(viewer)  # someone else's assignment
    assert kinds(head, mine="true") == [("phase_end", "طلب الإدارة")]  # head is responsible for the phase only
    item = admin.get("/api/calendar", params=params).json()["items"][0]
    assert item["link"].startswith(f"#/scenario?id=") and item["date"] >= _d(0)
    assert admin.get("/api/calendar", params={"date_from": _d(5), "date_to": _d(0)}).status_code == 422
    assert admin.get("/api/calendar", params={"date_from": _d(0), "date_to": _d(500)}).status_code == 422
    assert admin.get("/api/calendar").status_code == 200  # default: the current month
    norole = make_user("norole.r", [])
    assert norole.get("/api/calendar").status_code == 403


# ------------------------------------------------------------------ migration 0011
def test_migration_0011_up_and_down(admin):
    set_sod(admin, "off")
    sid = new_request(admin, "طلب")
    act(admin, sid, "start_study")
    act(admin, sid, "defer", reason="لاحقا", review_date=_d(5))
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    cols = "SELECT column_name FROM information_schema.columns WHERE table_name = 'scenario_requests'"
    try:
        command.downgrade(cfg, "0010")
        with eng.connect() as conn:
            assert "review_date" not in {r[0] for r in conn.execute(text(cols))}
            assert conn.execute(text("SELECT decision FROM scenario_requests")).scalar() == "deferred"
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            assert "review_date" in {r[0] for r in conn.execute(text(cols))}
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()
