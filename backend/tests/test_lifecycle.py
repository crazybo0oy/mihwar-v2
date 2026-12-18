"""2.0.0 batch 1: design requests (process 1) - lifecycle stages, request & study tab, decision, permissions,
separation of duties, KPI exclusion, upgrade of role permissions, migration 0007 up/down."""
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, select, text

from app.core.database import get_engine
from app.models.identity import Permission, Role, RolePermission
from app.services.bootstrap import bootstrap

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def opts(c, cat):
    return {o["code"]: o["id"] for o in c.get("/api/reference/options", params={"category": cat}).json()[cat]}


ENTITY: dict = {}


@pytest.fixture(autouse=True)
def requesting_entity(admin):
    r = admin.post("/api/reference/items", json={"category": "entity", "name_ar": "الجهة الطالبة التجريبية"})
    assert r.status_code == 201, r.text
    ENTITY["id"] = r.json()["id"]


def entity(_c=None):
    return ENTITY["id"]


def new_request(c, name="طلب تصميم سيناريو", **extra):
    r = c.post("/api/scenarios", json={"name_ar": name, "requesting_entity_id": entity(c), **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def card(c, sid):
    r = c.get(f"/api/scenarios/{sid}")
    assert r.status_code == 200, r.text
    return r.json()


def act(c, sid, action, expect=200, **body):
    v = card(c, sid)["lifecycle"]["request"]["version"]
    r = c.post(f"/api/scenarios/{sid}/stage", json={"action": action, "version": v, **body})
    assert r.status_code == expect, (action, r.status_code, r.text)
    return r.json()


def set_sod(admin, mode):
    r = admin.put("/api/settings/workflow", json={"mode": mode})
    assert r.status_code == 200, r.text


# ------------------------------------------------------------------ creation
def test_new_request_needs_requesting_entity_and_starts_as_new_request(admin):
    r = admin.post("/api/scenarios", json={"name_ar": "طلب بلا جهة"})
    assert r.status_code == 422  # origin defaults to "request": requesting entity is mandatory
    sid = new_request(admin)
    c = card(admin, sid)
    lc = c["lifecycle"]
    assert c["basic"]["origin"] == "request" and lc["stage"] == "new_request" and lc["is_request"]
    assert c["sections"]["administrative"]["requesting_entity_id"] == entity(admin)
    assert c["basic"]["created_by_name"]  # registrar = created_by
    assert lc["request"]["request_date"] and lc["request"]["version"] == 1
    assert [h["action"] for h in lc["history"]] == ["create"]
    assert lc["actions"]["start_study"] and lc["actions"]["approve"]  # 2.1.0: quick request (decide directly)


def test_inventory_card_takes_stage_from_operational_status(admin):
    st = opts(admin, "operational_status")
    r = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "قائم", "operational_status_id": st["in_testing"]})
    sid = r.json()["id"]
    c = card(admin, sid)
    assert c["basic"]["origin"] == "inventory" and c["lifecycle"]["stage"] == "acceptance"
    # editing the status keeps the inventory stage consistent (logged as status_sync)
    r = admin.put(f"/api/scenarios/{sid}/basic", json={"name_ar": "قائم", "operational_status_id": st["active"],
                                                         "version": c["basic"]["version"]})
    assert r.status_code == 200, r.text
    lc = r.json()["lifecycle"]
    assert lc["stage"] == "in_service" and lc["history"][0]["action"] == "status_sync"
    # request actions do not apply to inventory cards
    assert not any(lc["actions"][k] for k in ("start_study", "approve", "reject", "defer", "resume", "cancel"))
    assert admin.post(f"/api/scenarios/{sid}/stage", json={"action": "approve", "version": 0}).status_code == 409


# ------------------------------------------------------------------ transitions
def test_full_request_flow_with_study_tab_and_audit(admin):
    set_sod(admin, "off")
    sid = new_request(admin)
    pri = opts(admin, "priority")["high"]
    act(admin, sid, "start_study")
    v = card(admin, sid)["lifecycle"]["request"]["version"]
    r = admin.put(f"/api/scenarios/{sid}/request", json={
        "version": v, "requester_name": "ممثل الجهة", "requester_contact": "050", "idea_summary": "فكرة",
        "initial_study": "دراسة أولية للاحتياج", "feasibility": "feasible", "est_duration_days": 60,
        "est_effort_days": 25.5, "resources": "مطور + مصمم", "risks": "ضيق الوقت", "desired_date": "2027-03-01"})
    assert r.status_code == 200, r.text
    req = r.json()["lifecycle"]["request"]
    assert req["feasibility"] == "feasible" and req["study_by_name"] and req["study_date"]
    # stale version is refused
    assert admin.put(f"/api/scenarios/{sid}/request", json={"version": v}).status_code == 409
    c = act(admin, sid, "approve", priority_id=pri, reason="مناسب")
    assert c["lifecycle"]["stage"] == "approved_for_execution" and c["basic"]["priority_id"] == pri
    assert c["lifecycle"]["request"]["decision"] == "approved" and c["lifecycle"]["request"]["decided_by_name"]
    assert c["lifecycle"]["request"]["self_approved"] is True  # admin registered it; flagged even when SoD is off
    # 2.1.0: the request tab stays editable after the decision (audited)
    v = c["lifecycle"]["request"]["version"]
    assert admin.put(f"/api/scenarios/{sid}/request", json={"version": v, "tech_tools": "Unity"}).status_code == 200
    hist = admin.get(f"/api/scenarios/{sid}/stage-history").json()
    assert [h["action"] for h in hist] == ["approve", "start_study", "create"]
    # 2.1.0: one step back (reopens the decision) and forward again, reason optional
    c = act(admin, sid, "back")
    assert c["lifecycle"]["stage"] == "under_study" and c["lifecycle"]["request"]["decision"] is None
    c = act(admin, sid, "approve")
    assert c["lifecycle"]["actions"]["advance"] and act(admin, sid, "advance")["lifecycle"]["stage"] == "in_development"
    assert act(admin, sid, "back", reason="رجوع")["lifecycle"]["stage"] == "approved_for_execution"
    hist = admin.get(f"/api/scenarios/{sid}/stage-history").json()
    assert [h["action"] for h in hist][:4] == ["back", "advance", "approve", "back"]
    logs = admin.get("/api/audit-logs", params={"entity_type": "scenario", "page_size": 100}).json()["items"]
    actions = {x["action"] for x in logs if x["entity_id"] == sid}
    assert {"create", "stage_start_study", "stage_approve", "update"} <= actions
    # cancel after approval (before development); reason optional
    assert act(admin, sid, "cancel")["lifecycle"]["stage"] == "cancelled"


def test_defer_resume_reject_and_list_filters(admin):
    set_sod(admin, "off")
    sid = new_request(admin, "طلب مؤجل")
    act(admin, sid, "start_study")
    assert act(admin, sid, "defer", reason="لا توجد ميزانية")["lifecycle"]["stage"] == "deferred"
    act(admin, sid, "start_study", expect=409)
    assert act(admin, sid, "resume")["lifecycle"]["stage"] == "under_study"
    assert act(admin, sid, "reject", reason="غير مجد")["lifecycle"]["stage"] == "rejected"
    act(admin, sid, "resume", expect=409)
    other = new_request(admin, "طلب جديد آخر")
    admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "قائم"})
    ids = lambda **q: {x["id"] for x in admin.get("/api/scenarios", params=q).json()["items"]}  # noqa: E731
    assert ids(lifecycle_stage="rejected") == {sid}
    assert ids(stage_group="requests") == {sid, other}
    assert len(ids(origin="inventory")) == 1
    assert ids(requesting_entity_id=entity(admin)) == {sid, other}
    item = next(x for x in admin.get("/api/scenarios").json()["items"] if x["id"] == other)
    assert item["lifecycle_stage"] == "new_request" and item["origin"] == "request" and item["requesting"]


def test_admin_manual_stage_override_needs_reason(admin, make_user):
    sid = new_request(admin)
    assert admin.post(f"/api/scenarios/{sid}/stage/override", json={"stage": "in_development", "reason": ""}).status_code == 422
    r = admin.post(f"/api/scenarios/{sid}/stage/override", json={"stage": "in_development", "reason": "تصحيح بعد الترحيل"})
    assert r.status_code == 200 and r.json()["lifecycle"]["stage"] == "in_development"
    head = make_user("head.ovr", ["section_head"])
    assert head.post(f"/api/scenarios/{sid}/stage/override", json={"stage": "in_service", "reason": "محاولة"}).status_code == 403


def test_approved_card_lock_does_not_block_request_tab_or_decision(admin, db):
    set_sod(admin, "off")
    sid = new_request(admin)
    act(admin, sid, "start_study")
    with get_engine().begin() as conn:  # card documentation approved (data_status), independent of the request
        conn.execute(text("UPDATE scenarios SET data_status = 'approved' WHERE id = :i"), {"i": sid})
    c = card(admin, sid)
    assert c["permissions"]["basic"] is False  # the existing lock still protects the inventory tabs
    r = admin.put(f"/api/scenarios/{sid}/request", json={"version": c["lifecycle"]["request"]["version"],
                                                          "initial_study": "دراسة"})
    assert r.status_code == 200, r.text
    assert act(admin, sid, "approve")["lifecycle"]["stage"] == "approved_for_execution"


# ------------------------------------------------------------------ permissions
def test_permissions_employee_registers_and_studies_head_approves(admin, make_user):
    set_sod(admin, "enforce")
    emp = make_user("emp.req", ["employee"])
    head = make_user("head.req", ["section_head"])
    viewer = make_user("viewer.req", ["viewer"])
    prog = make_user("prog.req", ["programmer"])
    assert {"scenarios.create", "requests.study"} <= set(emp.get("/api/auth/me").json()["permissions"])
    assert prog.post("/api/scenarios", json={"name_ar": "x", "requesting_entity_id": entity(admin)}).status_code == 403
    sid = new_request(emp, "طلب الموظف")
    # the registrar sees the card they registered (no assignment needed)
    assert emp.get(f"/api/scenarios/{sid}").status_code == 200
    assert sid in {x["id"] for x in emp.get("/api/scenarios").json()["items"]}
    act(emp, sid, "start_study")
    v = card(emp, sid)["lifecycle"]["request"]["version"]
    assert emp.put(f"/api/scenarios/{sid}/request", json={"version": v, "initial_study": "دراسة الموظف"}).status_code == 200
    # employee cannot decide; viewer cannot do anything
    act(emp, sid, "approve", expect=403)
    v = card(admin, sid)["lifecycle"]["request"]["version"]
    assert viewer.put(f"/api/scenarios/{sid}/request", json={"version": v}).status_code == 403
    assert viewer.post(f"/api/scenarios/{sid}/stage", json={"action": "start_study", "version": v}).status_code == 403
    assert card(viewer, sid)["lifecycle"]["actions"]["approve"] is False
    # section head (not the registrar, not the study author) approves even under "enforce"
    c = act(head, sid, "approve")
    assert c["lifecycle"]["stage"] == "approved_for_execution" and c["lifecycle"]["request"]["self_approved"] is False
    # another employee does not see it
    emp2 = make_user("emp.other", ["employee"])
    assert emp2.get(f"/api/scenarios/{sid}").status_code == 404


# ------------------------------------------------------------------ separation of duties
def test_separation_of_duties_warn_is_default_and_needs_written_reason(admin, make_user):
    assert admin.get("/api/settings/workflow").json()["sod_request_approval"] == "off"  # 2.1.0 default
    set_sod(admin, "warn")
    head = make_user("head.sod", ["section_head"])
    sid = new_request(head, "طلب سجله رئيس القسم")
    act(head, sid, "start_study")
    assert card(head, sid)["lifecycle"]["sod"] == {"mode": "warn", "is_self": True}
    r = act(head, sid, "approve", expect=409)
    assert r["error"]["code"] == "self_approval_reason_required"
    c = act(head, sid, "approve", self_approval_reason="لا يوجد معتمد آخر في القسم حاليا")
    req = c["lifecycle"]["request"]
    assert req["self_approved"] is True and req["sod_mode"] == "warn" and req["self_approval_reason"]
    # visible in a list (registry filter) and in the audit log
    assert {x["id"] for x in admin.get("/api/scenarios", params={"self_approved": True}).json()["items"]} == {sid}
    log = admin.get("/api/audit-logs", params={"action": "stage_approve"}).json()["items"][0]
    assert "self_approved" in log["changes"]


def test_separation_of_duties_enforce_blocks_registrar_and_study_author(admin, make_user):
    set_sod(admin, "enforce")
    head1 = make_user("head.a", ["section_head"])
    head2 = make_user("head.b", ["section_head"])
    sid = new_request(head1)
    act(head1, sid, "start_study")
    assert act(head1, sid, "approve", expect=403, self_approval_reason="سبب مكتوب")["error"]["code"] == "sod_enforced"
    # head2 wrote the study -> also "self"
    v = card(head2, sid)["lifecycle"]["request"]["version"]
    head2.put(f"/api/scenarios/{sid}/request", json={"version": v, "initial_study": "دراسة ثانية"})
    act(head2, sid, "approve", expect=403)
    # reject/defer are not approvals: allowed
    assert act(head2, sid, "defer", reason="لاحقا")["lifecycle"]["stage"] == "deferred"
    # the setting change itself is audited and only admins may change it
    assert head1.put("/api/settings/workflow", json={"mode": "off"}).status_code == 403
    logs = admin.get("/api/audit-logs", params={"action": "settings_change"}).json()["items"]
    assert any("sod_request_approval" in (x["changes"] or "") for x in logs)


def test_separation_of_duties_off_allows_self_approval_without_reason(admin):
    set_sod(admin, "off")
    sid = new_request(admin)
    act(admin, sid, "start_study")
    c = act(admin, sid, "approve")
    assert c["lifecycle"]["request"]["self_approved"] is True and c["lifecycle"]["request"]["sod_mode"] == "off"


# ------------------------------------------------------------------ KPI / dashboard exclusion
def _kpis(c):
    """The 14 registry KPIs (the six 2.0.0 process KPIs measure the requests on purpose)."""
    from app.services.kpis import PROCESS_KPIS
    return {x["code"]: (x["numerator"], x["denominator"], x["value"]) for x in c.get("/api/kpis").json()["items"]
            if x["code"] not in PROCESS_KPIS}


def test_requests_are_excluded_from_kpis_dashboard_and_reports(admin):
    st = opts(admin, "operational_status")
    for name, status in (("قائم 1", "active"), ("قائم 2", "inactive"), ("قائم 3", None)):
        body = {"origin": "inventory", "name_ar": name}
        if status:
            body["operational_status_id"] = st[status]
        assert admin.post("/api/scenarios", json=body).status_code == 201
    before_k, before_d = _kpis(admin), admin.get("/api/dashboard").json()
    rep_before = admin.get("/api/reports/comprehensive").json()["count"]
    # requests in every request stage, some with data that would move KPIs if they were counted
    set_sod(admin, "off")
    a = new_request(admin, "طلب 1", operational_status_id=st["active"])
    b = new_request(admin, "طلب 2")
    act(admin, b, "start_study")
    c = new_request(admin, "طلب 3")
    act(admin, c, "start_study")
    act(admin, c, "reject", reason="غير مجد")
    assert a and _kpis(admin) == before_k
    after_d = admin.get("/api/dashboard").json()
    assert after_d["cards"] == before_d["cards"] and after_d["count"] == before_d["count"] == 3
    assert admin.get("/api/reports/comprehensive").json()["count"] == rep_before == 3
    # once approved for execution, the scenario enters the registry measures
    act(admin, b, "approve")
    assert admin.get("/api/dashboard").json()["count"] == 4


# ------------------------------------------------------------------ upgrade of role permissions
def test_upgrade_grants_new_permissions_to_existing_roles(db, make_user):
    # simulate a 1.1.0 installation: the two permissions do not exist, the employee cannot create
    new = list(db.scalars(select(Permission.id).where(Permission.code.in_(("requests.study", "requests.approve")))))
    db.execute(delete(RolePermission).where(RolePermission.permission_id.in_(new)))
    db.execute(delete(Permission).where(Permission.id.in_(new)))
    emp_role = db.scalar(select(Role).where(Role.code == "employee"))
    create = db.scalar(select(Permission.id).where(Permission.code == "scenarios.create"))
    db.execute(delete(RolePermission).where(RolePermission.role_id == emp_role.id, RolePermission.permission_id == create))
    db.commit()
    bootstrap(db)
    bootstrap(db)  # idempotent
    db.expire_all()
    have = {}
    for code in ("admin", "section_head", "employee", "viewer", "programmer", "reviewer"):
        role = db.scalar(select(Role).where(Role.code == code))
        have[code] = {p.code for p in role.permissions}
    assert {"requests.study", "requests.approve"} <= have["admin"] and {"requests.study", "requests.approve"} <= have["section_head"]
    assert {"requests.study", "scenarios.create"} <= have["employee"] and "requests.approve" not in have["employee"]
    assert not any(c.startswith("requests.") for r in ("viewer", "programmer", "reviewer") for c in have[r])


# ------------------------------------------------------------------ migration 0007 up / down
def test_migration_0007_backfills_existing_scenarios_and_downgrades(admin):
    st = opts(admin, "operational_status")
    ids = {}
    for name, status in (("قيد التطوير", "in_development"), ("قيد الاختبار", "in_testing"), ("فعال", "active"),
                         ("بلا حالة", None)):
        body = {"origin": "inventory", "name_ar": name}
        if status:
            body["operational_status_id"] = st[status]
        ids[name] = admin.post("/api/scenarios", json=body).json()["id"]
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    try:
        command.downgrade(cfg, "0006")
        with eng.connect() as conn:
            cols = {r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'scenarios'"))}
            tables = {r[0] for r in conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"))}
        assert not {"lifecycle_stage", "origin", "priority_id"} & cols
        assert not {"scenario_requests", "scenario_stage_history"} & tables
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            rows = dict(conn.execute(text("SELECT name_ar, lifecycle_stage FROM scenarios")).all())
            origins = {r[0] for r in conn.execute(text("SELECT origin FROM scenarios"))}
            hist = conn.execute(text("SELECT count(*) FROM scenario_stage_history WHERE action = 'migrate'")).scalar()
        assert rows == {"قيد التطوير": "in_development", "قيد الاختبار": "acceptance", "فعال": "in_service",
                        "بلا حالة": "in_service"}
        assert origins == {"inventory"} and hist == 4
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()
