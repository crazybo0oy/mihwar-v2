import datetime as dt

import pytest

from app.services import workflow


@pytest.fixture
def scen(admin):
    r = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو التكليفات"})
    assert r.status_code == 201
    return r.json()


def assign(admin, scenario_id, user, sections, **extra):
    r = admin.post("/api/assignments", json={"scenario_id": scenario_id, "assignee_id": user["id"],
                                             "sections": sections, **extra})
    return r


def card(c, sid):
    r = c.get(f"/api/scenarios/{sid}")
    assert r.status_code == 200, r.text
    return r.json()


def test_assignment_numbers_visibility_and_section_scope(admin, make_user, scen):
    prog = make_user("prog.wf", ["programmer"])
    emp = make_user("emp.wf", ["employee"])
    assert prog.get(f"/api/scenarios/{scen['id']}").status_code == 404
    r1 = assign(admin, scen["id"], prog.user, ["technical", "attachments"], due_date="2030-01-01", priority="high")
    assert r1.status_code == 201, r1.text
    r2 = assign(admin, scen["id"], emp.user, ["administrative", "training"])
    year = workflow.today_local().year
    assert r1.json()["assignment_no"] == f"ASG-{year}-0001" and r2.json()["assignment_no"] == f"ASG-{year}-0002"
    # Several employees on the same scenario, each sees it.
    assert prog.get("/api/scenarios").json()["total"] == 1 and emp.get("/api/scenarios").json()["total"] == 1
    c = card(prog, scen["id"])
    assert c["permissions"]["technical"] and not c["permissions"]["training"] and not c["permissions"]["basic"]
    assert prog.put(f"/api/scenarios/{scen['id']}/technical", json={"version": 0, "supported_os": "Windows"}).status_code == 200
    assert prog.put(f"/api/scenarios/{scen['id']}/training", json={"version": 0}).status_code == 403
    assert emp.put(f"/api/scenarios/{scen['id']}/technical", json={"version": 1}).status_code == 403
    assert emp.put(f"/api/scenarios/{scen['id']}/training", json={"version": 0, "training_need": "س"}).status_code == 200
    # Saving moved the assignee's task to in progress.
    mine = prog.get("/api/assignments/mine").json()
    assert mine["items"][0]["status"] == "in_progress" and mine["counts"]["open"] == 1
    # Notification for the new assignment.
    n = prog.get("/api/notifications").json()
    assert any(i["type_code"] == "assignment_new" for i in n["items"])


def test_assignee_must_hold_section_permission(admin, make_user, scen):
    viewer = make_user("viewer.wf", ["viewer"])
    prog = make_user("prog.wf2", ["programmer"])
    r = assign(admin, scen["id"], prog.user, ["training"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "assignee_lacks_permission"
    assert assign(admin, scen["id"], viewer.user, ["technical"]).status_code == 422
    assert prog.post("/api/assignments", json={"scenario_id": scen["id"], "assignee_id": prog.user["id"],
                                                "sections": ["technical"]}).status_code == 403


def test_full_workflow_submit_return_approve_reopen(admin, make_user, scen):
    emp = make_user("emp.flow", ["employee"])
    rev = make_user("rev.flow", ["reviewer"])
    head = make_user("head.flow", ["section_head"])
    assert assign(admin, scen["id"], emp.user, ["administrative"]).status_code == 201
    sid = scen["id"]
    c = card(emp, sid)
    assert c["workflow"]["actions"]["submit"] and not c["workflow"]["actions"]["approve"]
    r = emp.post(f"/api/scenarios/{sid}/workflow", json={"action": "submit", "version": c["basic"]["version"]})
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["basic"]["data_status"] == "pending_review"
    assert emp.put(f"/api/scenarios/{sid}/administrative", json={"version": 0}).status_code == 403  # locked
    assert emp.get("/api/assignments/mine").json()["items"][0]["status"] == "submitted"
    assert any(n["type_code"] == "workflow_submit" for n in rev.get("/api/notifications").json()["items"])
    # Return needs the return permission (2.1.0: the comment is optional).
    v = c["basic"]["version"]
    assert emp.post(f"/api/scenarios/{sid}/workflow", json={"action": "return", "comment": "x", "version": v}).status_code == 403
    r = rev.post(f"/api/scenarios/{sid}/workflow", json={"action": "return", "comment": "استكمل الجهة المستفيدة", "version": v})
    assert r.status_code == 200 and r.json()["basic"]["data_status"] == "returned"
    mine = emp.get("/api/assignments/mine").json()["items"][0]
    assert mine["status"] == "returned" and mine["reviewer_notes"] == "استكمل الجهة المستفيدة"
    assert any(n["type_code"] == "workflow_return" for n in emp.get("/api/notifications").json()["items"])
    assert emp.put(f"/api/scenarios/{sid}/administrative", json={"version": 0, "owner_name": "مالك"}).status_code == 200
    v = card(emp, sid)["basic"]["version"]
    assert emp.post(f"/api/scenarios/{sid}/workflow", json={"action": "submit", "version": v}).status_code == 200
    v = card(rev, sid)["basic"]["version"]
    # Reviewer forwards; reviewer cannot approve.
    assert rev.post(f"/api/scenarios/{sid}/workflow", json={"action": "approve", "version": v}).status_code == 403
    r = rev.post(f"/api/scenarios/{sid}/workflow", json={"action": "forward", "comment": "جاهزة", "version": v})
    assert r.status_code == 200
    r = head.post(f"/api/scenarios/{sid}/workflow", json={"action": "approve", "version": r.json()["basic"]["version"]})
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["basic"]["data_status"] == "approved"
    assert emp.get("/api/assignments/mine", params={"view": "done"}).json()["items"][0]["status"] == "completed"
    assert head.put(f"/api/scenarios/{sid}/basic", json={"name_ar": "تعديل", "version": c["basic"]["version"]}).status_code == 403
    assert [h["action"] for h in c["workflow"]["history"]] == ["approve", "forward", "submit", "return", "submit"]
    assert all(h["user_name"] for h in c["workflow"]["history"])
    # Reopen; afterwards the card is editable again.
    v = c["basic"]["version"]
    r = head.post(f"/api/scenarios/{sid}/workflow", json={"action": "reopen", "comment": "تحديث بيانات", "version": v})
    assert r.status_code == 200 and r.json()["basic"]["data_status"] == "in_progress"
    actions = [e["action"] for e in admin.get("/api/audit-logs", params={"entity_type": "scenario"}).json()["items"]]
    assert {"submit", "return", "approve", "forward", "reopen"} <= set(actions)


def test_stale_version_rejected_for_transition(admin, scen):
    c = card(admin, scen["id"])
    v = c["basic"]["version"]
    assert admin.put(f"/api/scenarios/{scen['id']}/basic", json={"name_ar": "أ ب", "version": v}).status_code == 200
    r = admin.post(f"/api/scenarios/{scen['id']}/workflow", json={"action": "submit", "version": v})
    assert r.status_code == 409


def test_completeness_formula_and_flags(admin, scen):
    sid = scen["id"]
    c = card(admin, sid)["completeness"]
    basic = c["sections"]["basic"]
    assert basic["applicable"] == 13 and basic["answered"] == 1 and basic["pct"] == round(100 / 13)
    assert c["sections"]["technical"]["answered"] == 0 and c["verified_pct"] == 0
    assert any(m["field"] == "name_en" for m in c["missing"])
    # Not applicable leaves the denominator; not available is answered but never verified.
    r = admin.post(f"/api/scenarios/{sid}/field-flags", json={"section_code": "basic", "field_name": "first_run_date",
                                                              "flag": "not_applicable"})
    assert r.status_code == 200
    r = admin.post(f"/api/scenarios/{sid}/field-flags", json={"section_code": "basic", "field_name": "name_en",
                                                              "flag": "not_available", "note": "لا يوجد اسم إنجليزي"})
    basic = r.json()["sections"]["basic"]
    assert basic["applicable"] == 12 and basic["answered"] == 2 and basic["pct"] == round(200 / 12)
    # Rule: no source files -> location not applicable.
    admin.put(f"/api/scenarios/{sid}/technical", json={"version": 0, "has_source_files": False})
    c = admin.get(f"/api/scenarios/{sid}/completeness").json()
    assert c["sections"]["technical"]["applicable"] == 14
    assert any(f["field"] == "source_location" and f["auto"] for f in c["flagged"])
    assert admin.post(f"/api/scenarios/{sid}/field-flags", json={"section_code": "basic", "field_name": "nope",
                                                                  "flag": "not_applicable"}).status_code == 422


def test_verification_cleared_by_edit(admin, make_user, scen):
    rev = make_user("rev.ver", ["reviewer"])
    sid = scen["id"]
    r = rev.post(f"/api/scenarios/{sid}/verifications", json={"section_code": "basic", "verified": True})
    assert r.status_code == 200
    c = r.json()
    assert c["sections"]["basic"]["verified_pct"] == round(100 / 13) and c["sections"]["basic"]["verified_at"]
    v = card(admin, sid)["basic"]["version"]
    admin.put(f"/api/scenarios/{sid}/basic", json={"name_ar": "اسم جديد", "version": v})
    assert admin.get(f"/api/scenarios/{sid}/completeness").json()["sections"]["basic"]["verified_at"] is None
    emp = make_user("emp.ver", ["employee"])
    assert emp.post(f"/api/scenarios/{sid}/verifications", json={"section_code": "basic"}).status_code == 403


def test_review_comments(admin, make_user, scen):
    emp = make_user("emp.cm", ["employee"])
    rev = make_user("rev.cm", ["reviewer"])
    viewer = make_user("viewer.cm", ["viewer"])
    assign(admin, scen["id"], emp.user, ["training"])
    sid = scen["id"]
    r = rev.post(f"/api/scenarios/{sid}/comments", json={"section_code": "training", "comment": "أضف الأهداف"})
    assert r.status_code == 201 and r.json()[0]["author_name"] == "مستخدم rev.cm"
    assert any(n["type_code"] == "review_comment" for n in emp.get("/api/notifications").json()["items"])
    cid = r.json()[0]["id"]
    r = emp.post(f"/api/scenarios/{sid}/comments/{cid}/resolve", json={"resolved": True})
    assert r.status_code == 200 and r.json()[0]["resolved_at"]
    assert viewer.post(f"/api/scenarios/{sid}/comments", json={"comment": "ممنوع"}).status_code == 403


def test_assignment_update_cancel_and_team(admin, make_user, scen):
    prog = make_user("prog.up", ["programmer"])
    a = assign(admin, scen["id"], prog.user, ["technical"]).json()
    r = admin.put(f"/api/assignments/{a['id']}", json={"sections": ["technical", "attachments"], "priority": "urgent",
                                                       "status": "cancelled", "version": a["version"]})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert prog.get("/api/scenarios").json()["total"] == 0  # cancelled assignment gives no access
    r = admin.put(f"/api/assignments/{a['id']}", json={"sections": ["technical"], "status": "new", "version": a["version"]})
    assert r.status_code == 409
    team = admin.get("/api/assignments/team").json()
    assert team == [] or all(t["assignee_name"] for t in team)
    assert prog.get("/api/assignments").status_code == 403
    own = prog.get("/api/assignments/mine", params={"view": "all"}).json()["items"]
    assert own[0]["status"] == "cancelled"


def test_due_and_overdue_notifications(admin, make_user, scen, db):
    emp = make_user("emp.due", ["employee"])
    today = workflow.today_local()
    assign(admin, scen["id"], emp.user, ["training"], due_date=(today + dt.timedelta(days=1)).isoformat())
    late = assign(admin, scen["id"], emp.user, ["usage"], due_date=(today - dt.timedelta(days=3)).isoformat()).json()
    assert late["overdue"] and late["days_left"] == -3
    res = workflow.run_due_notifications(db, force=True)
    assert res["due_soon"] == 1 and res["overdue"] == 1
    again = workflow.run_due_notifications(db, force=True)  # once only
    assert again["due_soon"] == 0 and again["overdue"] == 0
    types = [n["type_code"] for n in emp.get("/api/notifications").json()["items"]]
    assert "assignment_due_soon" in types and "assignment_overdue" in types
    assert emp.get("/api/assignments/mine", params={"view": "overdue"}).json()["total"] == 1


def test_review_queue(admin, make_user, scen):
    rev = make_user("rev.q", ["reviewer"])
    v = card(admin, scen["id"])["basic"]["version"]
    admin.post(f"/api/scenarios/{scen['id']}/workflow", json={"action": "submit", "version": v})
    q = rev.get("/api/review-queue").json()
    assert q["total"] == 1 and q["items"][0]["completeness_pct"] is not None and q["items"][0]["last_action"] == "submit"
    emp = make_user("emp.q", ["employee"])
    assert emp.get("/api/review-queue").status_code == 403


def test_personal_use_direct_approve_and_withdraw(admin, scen):
    """2.1.0: approve straight from data entry, withdraw a submission, notes optional."""
    sid = scen["id"]
    c = card(admin, sid)
    assert c["workflow"]["actions"]["approve"] and not c["evaluation_done"]
    r = admin.post(f"/api/scenarios/{sid}/workflow", json={"action": "submit", "version": c["basic"]["version"]})
    assert r.status_code == 200 and r.json()["workflow"]["actions"]["withdraw"]
    r = admin.post(f"/api/scenarios/{sid}/workflow", json={"action": "withdraw", "version": r.json()["basic"]["version"]})
    assert r.status_code == 200 and r.json()["basic"]["data_status"] == "in_progress"
    r = admin.post(f"/api/scenarios/{sid}/workflow", json={"action": "approve", "version": r.json()["basic"]["version"]})
    assert r.status_code == 200 and r.json()["basic"]["data_status"] == "approved"
    r = admin.post(f"/api/scenarios/{sid}/workflow", json={"action": "reopen", "version": r.json()["basic"]["version"]})
    assert r.status_code == 200 and r.json()["basic"]["data_status"] == "in_progress"
