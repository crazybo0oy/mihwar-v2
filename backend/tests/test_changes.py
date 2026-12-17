"""2.0.0 batch 4: change & improvement requests (process 3) - CHG numbering, status actions and history, minor vs
major rules, separation of duties, links with meetings / plan / SRS (change_req_id), inventory-card allowance,
creation from evaluation, permissions and upgrade grants, migration 0010 up/down with status mapping."""
import os
import re

from alembic import command
from alembic.config import Config
from sqlalchemy import delete, select, text

from app.core.database import get_engine
from app.models.identity import Permission, Role, RolePermission
from app.services.bootstrap import bootstrap
from tests.test_development import (  # noqa: F401
    approved_request, close, department, handover, meeting, mid_of, upload,
)
from tests.test_evaluation import opts
from tests.test_lifecycle import card, requesting_entity, set_sod  # noqa: F401
from tests.test_lifecycle import entity as entity_id

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHG_PERMS = {"changes.manage", "changes.approve"}


def inventory(c, name="سيناريو قائم"):
    r = c.post("/api/scenarios", json={"origin": "inventory", "name_ar": name})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def register(c, sid, expect=201, **extra):
    body = {"source": "requesting_entity", "requesting_entity_id": entity_id(), "change_type": "content_update",
            "opportunity": "تحديث محتوى المشهد الثالث", "justification": "تغير الإجراء المعتمد",
            "priority_id": opts(c, "priority")["high"], **extra}
    r = c.post(f"/api/scenarios/{sid}/changes", json=body)
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


def get(c, sid, cr):
    r = c.get(f"/api/scenarios/{sid}/changes/{cr['id']}")
    assert r.status_code == 200, r.text
    return r.json()


def study(c, sid, cr, size="minor", expect=200, **extra):
    r = c.put(f"/api/scenarios/{sid}/changes/{cr['id']}/study", json={
        "version": get(c, sid, cr)["version"], "change_size": size, "impact_summary": "أثر محدود",
        "impact_srs": "تحديث قسم السيناريو", "est_duration_days": 10, "estimated_cost": "500", **extra})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


def act(c, sid, cr, action, expect=200, **extra):
    r = c.post(f"/api/scenarios/{sid}/changes/{cr['id']}/action",
               json={"version": get(c, sid, cr)["version"], "action": action, **extra})
    assert r.status_code == expect, (action, r.status_code, r.text)
    return r.json()


def close_cr(c, sid, cr, expect=200, **extra):
    r = c.post(f"/api/scenarios/{sid}/changes/{cr['id']}/close", json={
        "version": get(c, sid, cr)["version"], "version_label": "2.0", "outcome": "تم تحديث المحتوى", **extra})
    assert r.status_code == expect, (r.status_code, r.text)
    return r.json()


def q(cr):
    return {"change_req_id": cr["id"]}


def approved_change(c, sid, size="minor"):
    set_sod(c, "off")
    cr = register(c, sid)
    study(c, sid, cr, size)
    return act(c, sid, cr, "approve")


# ------------------------------------------------------------------ numbering, register rules
def test_numbering_and_register_rules(admin):
    sid = inventory(admin)
    a = register(admin, sid)
    b = register(admin, sid, source="internal", requesting_entity_id=None)
    m1, m2 = (re.fullmatch(r"CHG-(\d{4})-(\d{4})", x["request_no"]) for x in (a, b))
    assert m1 and m2 and m1.group(1) == m2.group(1) and int(m2.group(2)) == int(m1.group(2)) + 1
    assert a["status"] == "proposed" and a["source_label"] == "الجهة الطالبة" and a["requesting_entity"]
    assert [h["action"] for h in a["history"]] == ["register"]
    assert register(admin, sid, expect=422, requesting_entity_id=None)["error"]["code"] == "entity_required"
    # a design request that is not in service yet cannot receive change requests
    req = approved_request(admin)
    assert register(admin, req, expect=409)["error"]["code"] == "change_not_allowed"
    # the card tab lists them with their numbers
    tab = admin.get(f"/api/scenarios/{sid}/improvements").json()
    assert {o["request_no"] for o in tab["opportunities"]} == {a["request_no"], b["request_no"]}
    assert tab["changes"]["allowed"] and tab["changes"]["can_register"]
    lst = admin.get("/api/improvements/opportunities", params={"source": "requesting_entity"}).json()
    assert [i["request_no"] for i in lst["items"]] == [a["request_no"]]


# ------------------------------------------------------------------ transitions
def test_transitions_only_through_actions(admin):
    set_sod(admin, "off")
    sid = inventory(admin)
    cr = register(admin, sid)
    act(admin, sid, cr, "approve", expect=409)  # proposed -> approve is not allowed
    act(admin, sid, cr, "start_study")
    assert act(admin, sid, cr, "approve", expect=422)["error"]["code"] == "size_required"
    assert act(admin, sid, cr, "reject", expect=422)["error"]["code"] == "reason_required"
    d = act(admin, sid, cr, "defer", reason="بعد الميزانية")
    assert d["status"] == "deferred" and d["decision"] == "deferred"
    assert act(admin, sid, cr, "resume")["status"] == "under_study"
    d = act(admin, sid, cr, "approve", change_size="major", priority_id=opts(admin, "priority")["urgent"])
    assert d["status"] == "approved" and d["change_size"] == "major" and d["priority_code"] == "urgent"
    assert study(admin, sid, cr, expect=409)["error"]["code"] == "study_locked"
    # the legacy edit route refuses status changes
    r = admin.put(f"/api/scenarios/{sid}/opportunities/{cr['id']}", json={
        "opportunity": "x" * 5, "priority_id": d["priority_id"], "status": "completed", "version": d["version"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "status_via_actions"
    assert close_cr(admin, sid, cr, expect=409)["error"]["code"] == "invalid_transition"  # not in progress
    d = act(admin, sid, cr, "cancel", reason="أُلغي بقرار الإدارة")
    assert d["status"] == "cancelled"
    assert [h["action"] for h in d["history"]] == ["cancel", "approve", "resume", "defer", "start_study", "register"]
    assert not any(d["actions"].values())
    # rejection path
    cr2 = register(admin, sid)
    study(admin, sid, cr2)  # saving the study moves proposed -> under_study
    assert act(admin, sid, cr2, "reject", reason="خارج النطاق")["status"] == "rejected"


# ------------------------------------------------------------------ separation of duties + notification
def test_separation_of_duties_and_decision_notification(admin, make_user):
    head = make_user("head.chg", ["section_head"])
    sid = inventory(admin)
    set_sod(admin, "warn")
    cr = register(head, sid)
    study(head, sid, cr)
    assert act(head, sid, cr, "approve", expect=409)["error"]["code"] == "self_approval_reason_required"
    set_sod(admin, "enforce")
    assert act(head, sid, cr, "approve", expect=403)["error"]["code"] == "sod_enforced"
    set_sod(admin, "warn")
    d = act(head, sid, cr, "approve", self_approval_reason="غياب رئيس القسم الآخر")
    assert d["self_approved"] and d["sod_mode"] == "warn" and d["self_approval_reason"]
    # another user's decision: not self, the registrar is notified
    cr2 = register(head, sid)
    study(head, sid, cr2)
    d = act(admin, sid, cr2, "approve")
    assert not d["self_approved"]
    notes = head.get("/api/notifications").json()["items"]
    assert any(n["type_code"] == "change_decision" and cr2["request_no"] in n["title"] for n in notes)


# ------------------------------------------------------------------ minor change on an inventory card
def test_minor_change_flow_on_inventory_card(admin):
    sid = inventory(admin)
    r = admin.put(f"/api/scenarios/{sid}/technical", json={"version": 0, "scenario_version": "1.0"})
    assert r.status_code == 200, r.text
    stage = card(admin, sid)["lifecycle"]["stage"]
    # b3 rule kept: no development records on an inventory card without an approved change request
    assert meeting(admin, sid, "developers", expect=409)["error"]["code"] == "not_a_request"
    cr = register(admin, sid)
    r = admin.post(f"/api/scenarios/{sid}/plan/phases", params=q(cr), json={"name": "مرحلة"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_change_status"  # not approved yet
    cr = approved_change(admin, sid, "minor")
    # minor: no SRS, no requirements-approval / acceptance meeting
    r = admin.post(f"/api/scenarios/{sid}/srs", params=q(cr), json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "major_only"
    r = admin.post(f"/api/scenarios/{sid}/meetings", params=q(cr),
                   json={"meeting_type": "acceptance_test", "meeting_date": "2027-01-10"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "major_only"
    # a developers meeting and a phase linked to the request; the first phase starts execution
    r = admin.post(f"/api/scenarios/{sid}/meetings", params=q(cr),
                   json={"meeting_type": "developers", "meeting_date": "2027-01-10"})
    assert r.status_code == 201, r.text
    assert r.json()["mode"] == "change" and len(r.json()["meetings"]) == 1
    r = admin.post(f"/api/scenarios/{sid}/plan/phases", params=q(cr), json={"name": "تحديث المحتوى"})
    assert r.status_code == 201, r.text
    ph = r.json()["phases"][0]
    assert get(admin, sid, cr)["status"] == "in_progress"
    assert close_cr(admin, sid, cr, expect=409)["error"]["code"] == "phases_not_passed"
    r = admin.post(f"/api/scenarios/{sid}/plan/phases/{ph['id']}/test", params=q(cr),
                   json={"version": ph["version"], "test_result": "pass"})
    assert r.status_code == 200, r.text
    # linked records do not show in the card's own development view
    assert admin.get(f"/api/scenarios/{sid}/development").json()["mode"] == "versions"
    d = close_cr(admin, sid, cr, released_on="2027-02-01")
    assert d["status"] == "completed" and d["closed_version"] == "2.0" and d["readiness"]["ready"]
    assert d["versions"] == [{"version_label": "2.0", "released_on": "2027-02-01", "handover_id": None}]
    c = card(admin, sid)
    assert c["sections"]["technical"]["scenario_version"] == "2.0"
    assert c["sections"]["technical"]["last_update_date"] == "2027-02-01"
    assert c["lifecycle"]["stage"] == stage  # the change never moves the scenario's stage
    vers = admin.get(f"/api/scenarios/{sid}/versions").json()
    assert vers[0]["source"] == "change" and vers[0]["change_req_id"] == cr["id"]
    assert close_cr(admin, sid, cr, expect=409)["error"]["code"] == "invalid_transition"
    logs = admin.get("/api/audit-logs", params={"entity_type": "change_request"}).json()["items"]
    assert {"change_register", "change_study", "change_approve", "change_start", "change_close"} <= \
        {x["action"] for x in logs}


# ------------------------------------------------------------------ major change on a card in service
def test_major_change_requires_srs_and_acceptance(admin):
    sid = inventory(admin, "سيناريو لتعديل جوهري")
    cr = approved_change(admin, sid, "major")
    # SRS linked to the request
    r = admin.post(f"/api/scenarios/{sid}/srs", params=q(cr), json={"change_summary": "تعديل جوهري"})
    assert r.status_code == 201, r.text
    v = r.json()["versions"][0]
    assert admin.get(f"/api/scenarios/{sid}/srs").json()["versions"] == []  # card's own SRS view untouched
    r = admin.put(f"/api/scenarios/{sid}/srs/{v['id']}", params=q(cr), json={
        "version": v["version"], "sections": [{"section_code": "introduction", "body": "نص المقدمة المعدل"}]})
    assert r.status_code == 200, r.text
    v = r.json()
    # an unlinked requirements meeting is not eligible; the linked one is
    att = upload(admin, sid)
    r = admin.post(f"/api/scenarios/{sid}/meetings", params=q(cr), json={
        "meeting_type": "requirements_approval", "meeting_date": "2027-01-12", "entity_rep_name": "ممثل الجهة",
        "minutes_att_id": att})
    assert r.status_code == 201, r.text
    m = mid_of(r.json(), "requirements_approval")
    r = admin.post(f"/api/scenarios/{sid}/meetings/{m['id']}/close", params=q(cr), json={"version": m["version"]})
    assert r.status_code == 200, r.text
    # closing before the SRS approval is refused (also start execution by an explicit action)
    act(admin, sid, cr, "start")
    assert close_cr(admin, sid, cr, expect=409)["error"]["code"] == "srs_required"
    r = admin.post(f"/api/scenarios/{sid}/srs/{v['id']}/approve", params=q(cr),
                   json={"version": v["version"], "meeting_id": m["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["versions"][0]["status"] == "approved"
    assert close_cr(admin, sid, cr, expect=409)["error"]["code"] == "acceptance_required"
    acc_att = upload(admin, sid, "قبول.pdf")
    r = admin.post(f"/api/scenarios/{sid}/meetings", params=q(cr), json={
        "meeting_type": "acceptance_test", "meeting_date": "2027-02-10", "minutes_att_id": acc_att})
    assert r.status_code == 201, r.text
    m2 = mid_of(r.json(), "acceptance_test")
    r = admin.post(f"/api/scenarios/{sid}/meetings/{m2['id']}/close", params=q(cr),
                   json={"version": m2["version"], "result": "accepted"})
    assert r.status_code == 200 and r.json()["acceptance_ok"], r.text
    dept = admin.get("/api/departments").json()[0]["id"]
    d = close_cr(admin, sid, cr, version_label="3.0", handover={
        "handover_date": "2027-02-15", "receiving_dept_id": dept, "receiver_name": "مستلم", "item_package": True})
    assert d["status"] == "completed" and d["handover"]["receiver_name"] == "مستلم"
    assert d["versions"][0]["handover_id"] and d["versions"][0]["released_on"] == "2027-02-15"
    assert card(admin, sid)["sections"]["technical"]["scenario_version"] == "3.0"
    # minutes used by a completed change request stay protected
    r = admin.post(f"/api/attachments/{acc_att}/archive", json={})
    assert r.status_code == 403 and r.json()["error"]["code"] == "attachment_locked"


# ------------------------------------------------------------------ change request on a request card in service
def test_change_on_request_card_in_service_keeps_stage(admin):
    sid = approved_request(admin, "طلب سلم")
    admin.post(f"/api/scenarios/{sid}/meetings", json={"meeting_type": "developers", "meeting_date": "2027-01-01"})
    handover(admin, sid, override_reason="تجاوز لاختبار طلب التعديل")
    assert card(admin, sid)["lifecycle"]["stage"] == "in_service"
    cr = approved_change(admin, sid, "minor")
    r = admin.put(f"/api/scenarios/{sid}/plan", params=q(cr), json={"version": 0, "methodology": "agile"})
    assert r.status_code == 200 and r.json()["plan"]["methodology"] == "agile", r.text
    assert admin.get(f"/api/scenarios/{sid}/development").json()["plan"]["methodology"] is None  # initial plan apart
    d = close_cr(admin, sid, cr, version_label="1.1")
    assert d["status"] == "completed" and card(admin, sid)["lifecycle"]["stage"] == "in_service"


# ------------------------------------------------------------------ evaluation -> change request (IMP-20)
def test_create_change_from_evaluation_gap_and_recommendation(admin):
    sid = inventory(admin)
    gap = admin.post(f"/api/scenarios/{sid}/gaps", json={
        "gap_type_id": opts(admin, "gap_type")["instructional"], "description": "أهداف غير قابلة للقياس",
        "cause": "غياب التحليل", "impact": "صعوبة القياس", "severity": "high"}).json()["gaps"][0]
    r = admin.post(f"/api/scenarios/{sid}/changes/from-evaluation", json={"gap_id": gap["id"]})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["source"] == "evaluation" and d["gap_id"] == gap["id"] and d["opportunity"] == gap["description"]
    assert "غياب التحليل" in d["justification"] and d["history"][0]["reason"] == "فجوة تقييم"
    rec = admin.put(f"/api/scenarios/{sid}/recommendation", json={
        "recommendation": "improve_technical", "priority_id": opts(admin, "priority")["urgent"],
        "justification": "أداء منخفض", "current_version": None}).json()["recommendation"]
    r = admin.post(f"/api/scenarios/{sid}/changes/from-evaluation", json={"recommendation_id": rec["id"]})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["change_type"] == "technical_update" and d["recommendation_id"] == rec["id"]
    assert d["priority_code"] == "urgent" and d["justification"] == "أداء منخفض"
    assert admin.post(f"/api/scenarios/{sid}/changes/from-evaluation", json={}).status_code == 422


# ------------------------------------------------------------------ permissions
def test_permissions(admin, make_user):
    sid = inventory(admin)
    viewer = make_user("viewer.chg", ["viewer"])
    reviewer = make_user("rev.chg", ["reviewer"])
    head = make_user("head.chg2", ["section_head"])
    assert viewer.get(f"/api/scenarios/{sid}/improvements").status_code == 200
    register(viewer, sid, expect=403)
    register(reviewer, sid, expect=403)
    cr = register(head, sid)
    assert viewer.get(f"/api/scenarios/{sid}/changes/{cr['id']}").status_code == 200
    r = viewer.post(f"/api/scenarios/{sid}/changes/{cr['id']}/action", json={"version": 1, "action": "start_study"})
    assert r.status_code == 403


def test_upgrade_grants_change_permissions(db):
    custom = Role(code="custom_imp", name_ar="دور مخصص", name_en="Custom", description="x", is_system=False, sort_order=99)
    db.add(custom)
    db.flush()
    imp = db.scalar(select(Permission).where(Permission.code == "improvements.manage"))
    db.add(RolePermission(role_id=custom.id, permission_id=imp.id))
    new = list(db.scalars(select(Permission.id).where(Permission.code.in_(CHG_PERMS))))
    db.execute(delete(RolePermission).where(RolePermission.permission_id.in_(new)))
    db.execute(delete(Permission).where(Permission.id.in_(new)))
    db.commit()
    bootstrap(db)
    bootstrap(db)
    db.expire_all()
    have = {code: {p.code for p in db.scalar(select(Role).where(Role.code == code)).permissions}
            for code in ("admin", "section_head", "employee", "programmer", "reviewer", "viewer", "custom_imp")}
    assert CHG_PERMS <= have["admin"] and CHG_PERMS <= have["section_head"] and CHG_PERMS <= have["employee"]
    assert not any(CHG_PERMS & have[r] for r in ("programmer", "reviewer", "viewer"))
    assert "changes.manage" in have["custom_imp"] and "changes.approve" not in have["custom_imp"]


# ------------------------------------------------------------------ migration 0010 up / down
def test_migration_0010_status_mapping_up_and_down(admin):
    set_sod(admin, "off")
    sid = inventory(admin)
    a = register(admin, sid)
    study(admin, sid, a)  # under_study
    b = register(admin, sid)
    study(admin, sid, b)
    act(admin, sid, b, "reject", reason="مرفوض")
    c = register(admin, sid)  # proposed
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    try:
        command.downgrade(cfg, "0009")
        with eng.connect() as conn:
            st = dict(conn.execute(text("SELECT id, status FROM improvement_opportunities")).all())
            cols = {r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'improvement_opportunities'"))}
            tables = {r[0] for r in conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"))}
        assert {str(k): v for k, v in st.items()} == {a["id"]: "proposed", b["id"]: "cancelled", c["id"]: "proposed"}
        assert "request_no" not in cols and "change_size" not in cols and "change_req_history" not in tables
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            rows = conn.execute(text("SELECT request_no, source FROM improvement_opportunities ORDER BY request_no")).all()
            hist = conn.execute(text("SELECT count(*) FROM change_req_history WHERE action = 'migrate'")).scalar()
            names = [r[0] for r in conn.execute(text(
                "SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid WHERE t.relname IN "
                "('improvement_opportunities','change_req_history') AND conname NOT LIKE 'fk_improvement_%' "
                "AND conname NOT LIKE 'pk_improvement_%'"))]
            names += [r[0] for r in conn.execute(text(
                "SELECT indexname FROM pg_indexes WHERE tablename = 'change_req_history'"))]
        assert len(rows) == 3 and all(re.fullmatch(r"CHG-\d{4}-\d{4}", n) and s == "evaluation" for n, s in rows)
        assert hist == 3
        assert "ck_impr_opp_status" in names and max(len(n) for n in names) <= 30, [n for n in names if len(n) > 30]
        # the counter continues after the back-filled numbers
        nxt = register(admin, sid)["request_no"]
        assert nxt not in {n for n, _ in rows}
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()
