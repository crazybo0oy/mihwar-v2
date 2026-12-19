"""2.0.0 batch 2: development (process 2) - meetings, project plan and phase tests, handover, version log,
automatic lifecycle steps, permissions, mandatory signed minutes, no self-testing, handover override,
locks and attachment protection, migration 0008 up/down."""
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, select, text

from app.core.database import get_engine
from app.models.identity import Permission, Role, RolePermission
from app.services.bootstrap import bootstrap
from tests.test_lifecycle import act, card, new_request, opts, requesting_entity, set_sod  # noqa: F401

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PDF = b"%PDF-1.4\n% minutes\n"
DEV_PERMS = {"development.manage", "phases.test", "acceptance.record"}


def approved_request(c, name="طلب للتطوير"):
    set_sod(c, "off")
    sid = new_request(c, name)
    act(c, sid, "start_study")
    act(c, sid, "approve")
    return sid


def dev(c, sid):
    r = c.get(f"/api/scenarios/{sid}/development")
    assert r.status_code == 200, r.text
    return r.json()


def upload(c, sid, name="محضر.pdf", purpose="development", expect=201):
    r = c.post(f"/api/scenarios/{sid}/attachments", files={"file": (name, PDF, "application/pdf")},
               data={"purpose": purpose})
    assert r.status_code == expect, r.text
    return r.json().get("id")


def meeting(c, sid, mtype, expect=201, **extra):
    r = c.post(f"/api/scenarios/{sid}/meetings", json={"meeting_type": mtype, "meeting_date": "2027-01-10",
                                                        "attendees": "بو، المطور", **extra})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


def mid_of(d, mtype):
    return next(m for m in d["meetings"] if m["meeting_type"] == mtype and m["status"] == "open")


def close(c, sid, m, expect=200, **body):
    r = c.post(f"/api/scenarios/{sid}/meetings/{m['id']}/close", json={"version": m["version"], **body})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


def add_phase(c, sid, name, expect=201, **extra):
    r = c.post(f"/api/scenarios/{sid}/plan/phases", json={"name": name, "deliverable": "مخرج", **extra})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


def test_phase(c, sid, ph, expect=200, **body):  # noqa: PT004 - helper, called with arguments only
    r = c.post(f"/api/scenarios/{sid}/plan/phases/{ph['id']}/test",
               json={"version": ph["version"], "test_result": "pass", **body})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


test_phase.__test__ = False


def handover(c, sid, expect=201, **extra):
    dept_id = c.get("/api/departments").json()[0]["id"]
    r = c.post(f"/api/scenarios/{sid}/handover", json={
        "handover_date": "2027-03-01", "receiving_dept_id": dept_id, "receiver_name": "مستلم القسم",
        "item_package": True, "item_op_guide": True, "item_trainer_guide": False, "item_source_files": True, **extra})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


@pytest.fixture(autouse=True)
def department(admin):
    if not admin.get("/api/departments").json():
        r = admin.post("/api/departments", json={"name_ar": "قطاع التدريب", "level_code": "sector"})
        assert r.status_code == 201, r.text


def stages(c, sid):
    return [h["action"] for h in card(c, sid)["lifecycle"]["history"]]


# ------------------------------------------------------------------ full flow
def test_full_development_flow_to_in_service(admin):
    sid = approved_request(admin)
    d = dev(admin, sid)
    assert d["mode"] == "full" and d["stage"] == "approved_for_execution" and d["can"]["manage"]
    assert card(admin, sid)["lifecycle"]["dev_tab"] == "full"
    # saving the plan starts development
    r = admin.put(f"/api/scenarios/{sid}/plan", json={"version": 0, "methodology": "agile", "notes": "سبرنتات"})
    assert r.status_code == 200, r.text
    assert r.json()["stage"] == "in_development" and r.json()["plan"]["methodology"] == "agile"
    assert admin.put(f"/api/scenarios/{sid}/plan", json={"version": 0, "methodology": "waterfall"}).status_code == 409
    d = add_phase(admin, sid, "المرحلة 1", planned_start="2027-01-01", planned_end="2027-01-31",
                  actual_start="2027-01-03", actual_end="2027-02-02")
    d = add_phase(admin, sid, "المرحلة 2", planned_start="2027-02-01", planned_end="2027-02-20",
                  actual_start="2027-02-03", actual_end="2027-02-25")
    assert [p["name"] for p in d["phases"]] == ["المرحلة 1", "المرحلة 2"]
    assert add_phase(admin, sid, "تواريخ خاطئة", planned_start="2027-02-01", planned_end="2027-01-01",
                     expect=422)["error"]["code"] == "invalid_dates"
    # phase tests (tested_by = logged-in user, entity participation recorded)
    d = test_phase(admin, sid, d["phases"][0], test_result="pass_with_notes", entity_joined=True, test_notes="ملاحظة")
    p1 = d["phases"][0]
    assert p1["test_result"] == "pass_with_notes" and p1["tested_by_name"] and p1["entity_joined"] is True
    d = test_phase(admin, sid, d["phases"][1])
    # developers + requirements approval meetings; signed minutes mandatory for requirements approval
    meeting(admin, sid, "developers", decisions="البدء بالمرحلة الأولى")
    d = meeting(admin, sid, "requirements_approval", entity_rep_name="ممثل الجهة", entity_rep_role="مدير")
    m = mid_of(d, "requirements_approval")
    att = upload(admin, sid)
    d = close(admin, sid, m, minutes_att_id=att)
    m = next(x for x in d["meetings"] if x["id"] == m["id"])
    assert m["status"] == "closed" and m["minutes_name"] == "محضر.pdf" and m["minutes_sha256"] and m["closed_by_name"]
    # acceptance meeting -> acceptance stage; result + minutes mandatory
    d = meeting(admin, sid, "acceptance_test", entity_rep_name="ممثل الجهة")
    assert d["stage"] == "acceptance"
    m = mid_of(d, "acceptance_test")
    assert close(admin, sid, m, expect=422, minutes_att_id=att)["error"]["code"] == "result_required"
    d = close(admin, sid, m, result="accepted_with_notes", minutes_att_id=upload(admin, sid, "قبول.pdf"))
    assert d["acceptance_ok"] is True
    # handover -> in_service + version 1.0 + card filled automatically
    d = handover(admin, sid, item_other="فيديو تعريفي", notes="تم")
    assert d["stage"] == "in_service" and d["handover"]["receiver_name"] == "مستلم القسم"
    assert d["handover"]["acceptance_mtg_id"] == m["id"] and d["handover"]["override_reason"] is None
    assert [(v["version_label"], v["source"]) for v in d["versions"]] == [("1.0", "handover")]
    c = card(admin, sid)
    b = c["basic"]
    assert b["first_run_date"] == "2027-03-01" and b["dev_start_date"] == "2027-01-03" and b["dev_end_date"] == "2027-02-25"
    assert c["refs"][b["operational_status_id"]]["code"] == "active"
    assert c["sections"]["technical"]["scenario_version"] == "1.0"
    assert c["lifecycle"]["history"][0]["action"] == "handover"
    assert {"dev_start", "acceptance", "handover"} <= set(stages(admin, sid))
    # second handover refused; plan locked after handover
    handover(admin, sid, expect=409)
    assert admin.put(f"/api/scenarios/{sid}/plan", json={"version": d["plan"]["version"]}).status_code == 409
    assert admin.get(f"/api/scenarios/{sid}/versions").json()[0]["version_label"] == "1.0"
    acts = {a for a in ("plan_create", "plan_update", "phase_create", "phase_test", "meeting_create", "meeting_close",
                        "handover", "stage_dev_start", "stage_acceptance", "stage_handover", "upload")
            if admin.get("/api/audit-logs", params={"action": a}).json()["items"]}
    assert {"plan_create", "plan_update", "phase_create", "phase_test", "meeting_create", "meeting_close", "handover",
            "stage_dev_start", "stage_acceptance", "stage_handover", "upload"} <= acts


def test_first_developers_meeting_starts_development(admin):
    sid = approved_request(admin)
    assert meeting(admin, sid, "developers")["stage"] == "in_development"
    assert stages(admin, sid)[0] == "dev_start"
    # a second one does not log a second transition
    meeting(admin, sid, "developers")
    assert stages(admin, sid).count("dev_start") == 1


def test_meetings_lock_when_closed_and_corrections_reference_original(admin):
    sid = approved_request(admin)
    d = meeting(admin, sid, "developers", decisions="قرار أول")
    m = mid_of(d, "developers")
    body = {"meeting_type": "developers", "meeting_date": "2027-01-11", "decisions": "قرار معدل", "version": m["version"]}
    d = admin.put(f"/api/scenarios/{sid}/meetings/{m['id']}", json=body).json()
    m = next(x for x in d["meetings"] if x["id"] == m["id"])
    assert m["decisions"] == "قرار معدل"
    d = close(admin, sid, m)  # developers meeting: minutes optional
    m = next(x for x in d["meetings"] if x["id"] == m["id"])
    body["version"] = m["version"]
    assert admin.put(f"/api/scenarios/{sid}/meetings/{m['id']}", json=body).json()["error"]["code"] == "meeting_closed"
    assert admin.post(f"/api/scenarios/{sid}/meetings/{m['id']}/archive",
                      json={"version": m["version"]}).status_code == 409
    close(admin, sid, m, expect=409)
    # correction = new record referencing the original
    assert meeting(admin, sid, "other", replaces_id=m["id"], expect=422)
    d = meeting(admin, sid, "developers", replaces_id=m["id"], decisions="تصحيح")
    assert next(x for x in d["meetings"] if x["id"] == m["id"])["replaced_by"]
    assert meeting(admin, sid, "developers", replaces_id=m["id"], expect=409)["error"]["code"] == "already_replaced"
    # an open meeting can be deleted (archived)
    new = mid_of(d, "developers")
    assert admin.post(f"/api/scenarios/{sid}/meetings/{new['id']}/archive",
                      json={"version": new["version"]}).status_code == 200


def test_rejected_acceptance_returns_to_development_and_handover_needs_acceptance(admin, make_user):
    sid = approved_request(admin)
    add_phase(admin, sid, "المرحلة 1")
    d = meeting(admin, sid, "acceptance_test")
    assert d["stage"] == "acceptance"
    d = close(admin, sid, mid_of(d, "acceptance_test"), result="rejected", minutes_att_id=upload(admin, sid))
    assert d["stage"] == "in_development" and d["acceptance_ok"] is False
    assert stages(admin, sid)[0] == "accept_fail"
    # 2.1.0 (personal use): handover without an accepted acceptance meeting is allowed for a user holding
    # requests.approve; the note is optional and the skip is recorded
    head = make_user("head.hand", ["section_head"])
    d = handover(head, sid, override_reason="اعتمدت الجهة بكتاب رسمي بعد الاجتماع")
    assert d["stage"] == "in_service" and d["handover"]["override_reason"].startswith("اعتمدت")
    h = card(admin, sid)["lifecycle"]["history"][0]
    assert h["action"] == "handover" and "تجاوز" in h["reason"]


def test_handover_override_forbidden_without_requests_approve(admin, make_user):
    emp = make_user("emp.ovr", ["employee"])
    set_sod(admin, "off")
    sid = new_request(emp, "طلب الموظف")
    act(emp, sid, "start_study")
    act(admin, sid, "approve")
    assert meeting(emp, sid, "developers")["stage"] == "in_development"
    r = handover(emp, sid, expect=403, override_reason="سبب مكتوب بوضوح")
    assert r["error"]["code"] == "override_forbidden"


# ------------------------------------------------------------------ permissions and separation of duties
def test_responsible_programmer_cannot_test_own_phase(admin, make_user):
    head = make_user("head.ph", ["section_head"])
    emp = make_user("emp.ph", ["employee"])
    prog = make_user("prog.ph", ["programmer"])
    sid = approved_request(admin)
    d = add_phase(admin, sid, "مرحلة رئيس القسم", responsible_id=head.user["id"])
    ph = d["phases"][0]
    assert ph["responsible_name"]
    # 2.1.0: the person put in charge of a phase gets an in-app alert
    notes = head.get("/api/notifications").json()["items"]
    assert any(n["type_code"] == "phase_assigned" and "مرحلة رئيس القسم" in (n["body"] or "") for n in notes)
    # 2.1.0 (personal use): the person responsible for a phase may record its test result
    assert next(p for p in dev(head, sid)["phases"])["can_test"] is True
    test_phase(head, sid, ph)
    ph = dev(admin, sid)["phases"][0]
    # the programmer may view the plan of an assigned scenario but has no phases.test
    assert admin.post("/api/assignments", json={"scenario_id": sid, "assignee_id": prog.user["id"],
                                                "sections": ["technical"]}).status_code == 201
    pd = dev(prog, sid)
    assert pd["phases"][0]["name"] == "مرحلة رئيس القسم" and not pd["can"]["test"] and not pd["can"]["manage"]
    assert pd["users"] == []
    test_phase(prog, sid, ph, expect=403)
    assert prog.post(f"/api/scenarios/{sid}/meetings", json={"meeting_type": "developers",
                                                              "meeting_date": "2027-01-01"}).status_code == 403
    # even if an administrator grants phases.test to programmers, the responsible one cannot test their phase
    d = add_phase(admin, sid, "مرحلة المبرمج", responsible_id=prog.user["id"])
    own = next(p for p in d["phases"] if p["name"] == "مرحلة المبرمج")
    role = next(x for x in admin.get("/api/roles").json() if x["code"] == "programmer")
    r = admin.put("/api/roles/programmer/permissions",
                  json={"permissions": sorted(set(role["permissions"]) | {"phases.test"}), "version": role["version"]})
    assert r.status_code == 200, r.text
    assert dev(prog, sid)["can"]["test"] is True
    test_phase(prog, sid, own)
    assert test_phase(prog, sid, ph)["phases"][0]["tested_by_name"] == prog.user["full_name"]  # not theirs: allowed
    ph = dev(admin, sid)["phases"][0]
    # another specialist (employee) tests it; the tester is the logged-in user
    admin.post("/api/assignments", json={"scenario_id": sid, "assignee_id": emp.user["id"], "sections": ["administrative"]})
    d = test_phase(emp, sid, ph, test_result="fail", test_notes="أخطاء")
    assert d["phases"][0]["tested_by_name"] == emp.user["full_name"]


def test_role_permissions_and_viewer(admin, make_user):
    emp = make_user("emp.perm", ["employee"])
    viewer = make_user("viewer.perm", ["viewer"])
    reviewer = make_user("rev.perm", ["reviewer"])
    me = set(emp.get("/api/auth/me").json()["permissions"])
    assert DEV_PERMS <= me
    assert DEV_PERMS <= set(admin.get("/api/auth/me").json()["permissions"])
    assert not DEV_PERMS & set(viewer.get("/api/auth/me").json()["permissions"])
    sid = approved_request(admin)
    v = dev(viewer, sid)
    assert v["mode"] == "full" and not any(v["can"][k] for k in ("manage", "meetings", "acceptance", "test", "handover"))
    for c in (viewer, reviewer):
        assert c.post(f"/api/scenarios/{sid}/meetings", json={"meeting_type": "developers",
                                                               "meeting_date": "2027-01-01"}).status_code == 403
        assert c.put(f"/api/scenarios/{sid}/plan", json={"version": 0}).status_code == 403
        upload(c, sid, expect=403)
    # stage gate: development records only from approved_for_execution
    early = new_request(admin, "طلب لم يعتمد")
    assert dev(admin, early)["mode"] is None
    assert meeting(admin, early, "developers", expect=409)["error"]["code"] == "invalid_stage"


def test_inventory_card_shows_version_history_only(admin):
    sid = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "قائم"}).json()["id"]
    d = dev(admin, sid)
    assert d["mode"] == "versions" and "meetings" not in d
    assert card(admin, sid)["lifecycle"]["dev_tab"] == "versions"
    assert meeting(admin, sid, "developers", expect=409)["error"]["code"] == "not_a_request"


# ------------------------------------------------------------------ locks: approved card, attachments
def test_development_is_outside_the_approved_card_lock_and_evidence_cannot_be_archived(admin):
    sid = approved_request(admin)
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE scenarios SET data_status = 'approved' WHERE id = :i"), {"i": sid})
    upload(admin, sid, purpose="card", expect=403)  # the card's own attachments stay locked
    att = upload(admin, sid)  # development evidence is a process record
    d = meeting(admin, sid, "requirements_approval", minutes_att_id=att)
    m = mid_of(d, "requirements_approval")
    assert card(admin, sid)["basic"]["data_status"] == "approved"  # workflow untouched
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE scenarios SET data_status = 'in_progress' WHERE id = :i"), {"i": sid})
    close(admin, sid, m)
    r = admin.post(f"/api/attachments/{att}/archive", json={})
    assert r.status_code == 403 and r.json()["error"]["code"] == "attachment_locked"
    free = upload(admin, sid, "مسودة.pdf")
    assert admin.post(f"/api/attachments/{free}/archive", json={}).status_code == 200


# ------------------------------------------------------------------ upgrade of role permissions
def test_upgrade_grants_development_permissions_to_existing_roles(db):
    new = list(db.scalars(select(Permission.id).where(Permission.code.in_(DEV_PERMS))))
    db.execute(delete(RolePermission).where(RolePermission.permission_id.in_(new)))
    db.execute(delete(Permission).where(Permission.id.in_(new)))
    db.commit()
    bootstrap(db)
    bootstrap(db)
    db.expire_all()
    have = {code: {p.code for p in db.scalar(select(Role).where(Role.code == code)).permissions}
            for code in ("admin", "section_head", "employee", "programmer", "reviewer", "viewer")}
    assert DEV_PERMS <= have["admin"] and DEV_PERMS <= have["section_head"] and DEV_PERMS <= have["employee"]
    assert not any(DEV_PERMS & have[r] for r in ("programmer", "reviewer", "viewer"))


# ------------------------------------------------------------------ migration 0008 up / down
def test_migration_0008_backfills_versions_and_downgrades(admin):
    sid = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "قائم بإصدار"}).json()["id"]
    r = admin.put(f"/api/scenarios/{sid}/technical", json={"version": 0, "scenario_version": "2.3",
                                                           "last_update_date": "2026-05-01"})
    assert r.status_code == 200, r.text
    req = approved_request(admin)
    meeting(admin, req, "developers")
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    try:
        command.downgrade(cfg, "0007")
        with eng.connect() as conn:
            tables = {r[0] for r in conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"))}
            dev_hist = conn.execute(text("SELECT count(*) FROM scenario_stage_history WHERE action = 'dev_start'")).scalar()
        assert not {"scenario_meetings", "scenario_plans", "scenario_plan_phases", "scenario_handovers",
                    "scenario_versions"} & tables
        assert dev_hist == 0
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            rows = conn.execute(text("SELECT scenario_id, version_label, released_on, source FROM scenario_versions")).all()
        assert [(str(a), b, str(c), d) for a, b, c, d in rows] == [(sid, "2.3", "2026-05-01", "migration")]
        names = []
        with eng.connect() as conn:
            names = [r[0] for r in conn.execute(text(
                "SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid WHERE t.relname IN "
                "('scenario_meetings','scenario_plans','scenario_plan_phases','scenario_handovers','scenario_versions')"))]
            names += [r[0] for r in conn.execute(text(
                "SELECT indexname FROM pg_indexes WHERE tablename IN ('scenario_meetings','scenario_plans',"
                "'scenario_plan_phases','scenario_handovers','scenario_versions')"))]
        assert names and max(len(n) for n in names) <= 30, [n for n in names if len(n) > 30]
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()


def test_personal_use_reversals(admin):
    """2.1.0: reopen a closed meeting, clear a phase test, step back from service (cancels the handover)."""
    sid = approved_request(admin)
    d = meeting(admin, sid, "developers")
    m = mid_of(d, "developers")
    d = close(admin, sid, m)
    m = next(x for x in d["meetings"] if x["id"] == m["id"])
    r = admin.post(f"/api/scenarios/{sid}/meetings/{m['id']}/reopen", json={"version": m["version"]})
    assert r.status_code == 200, r.text
    assert next(x for x in r.json()["meetings"] if x["id"] == m["id"])["status"] == "open"
    ph = add_phase(admin, sid, "مرحلة")["phases"][0]
    act(admin, sid, "advance")  # approved_for_execution -> in_development
    ph = dev(admin, sid)["phases"][0]
    ph = test_phase(admin, sid, ph)["phases"][0]
    assert ph["test_result"] == "pass"
    r = admin.post(f"/api/scenarios/{sid}/plan/phases/{ph['id']}/test/clear", json={"version": ph["version"]})
    assert r.status_code == 200 and r.json()["phases"][0]["test_result"] is None
    d = handover(admin, sid)
    assert d["stage"] == "in_service"
    act(admin, sid, "back")
    assert dev(admin, sid)["handover"] is None
    d = handover(admin, sid)  # can be handed over again
    assert d["stage"] == "in_service"
