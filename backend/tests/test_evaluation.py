"""Phase 4: evaluation criteria versions, weighted result and coverage, gaps, opportunities, recommendations."""
import datetime as dt

import pytest
from sqlalchemy import update

from app.models.evaluation import ScenarioEvaluation
from app.services import evaluations, workflow


@pytest.fixture
def scen(admin):
    r = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو التقييم"})
    assert r.status_code == 201
    return r.json()


def opts(c, cat):
    return {o["code"]: o["id"] for o in c.get("/api/reference/options", params={"category": cat}).json()[cat]}


def start(c, sid, **kw):
    r = c.post(f"/api/scenarios/{sid}/evaluations", json=kw)
    assert r.status_code == 201, r.text
    return r.json()


def save(c, ev, changes, **extra):
    scores = []
    for s in ev["scores"]:
        ch = changes.get(s["name_ar"])
        if ch:
            scores.append({"id": s["id"], **ch})
    return c.put(f"/api/evaluations/{ev['id']}", json={"version": ev["version"], "scores": scores, **extra})


def test_default_criteria_seeded_with_equal_weights(admin):
    data = admin.get("/api/evaluation-criteria").json()
    assert data["current_set_no"] == 1 and len(data["criteria"]) == 10
    assert sum(c["weight"] for c in data["criteria"]) == 100
    assert data["criteria"][0]["name_ar"] == "جودة البيانات والتوثيق"


def test_weighted_result_and_coverage():
    # not-evaluated never counts as met: it lowers coverage, and the result is marked partial
    r = evaluations.compute([("scored", 5, 20), ("scored", 3, 20), ("not_evaluated", None, 40),
                             ("not_applicable", None, 20)])
    assert r["result_score"] == 4.0 and r["result_pct"] == 80 and r["level"] == "جيد"
    assert r["coverage_pct"] == 50 and r["partial"] is True
    w = evaluations.compute([("scored", 4, 30), ("scored", 2, 10)])
    assert w["result_score"] == 3.5 and w["coverage_pct"] == 100 and not w["partial"]
    empty = evaluations.compute([("not_evaluated", None, 50), ("not_evaluated", None, 50)])
    assert empty["result_score"] is None and empty["coverage_pct"] == 0 and empty["level"] is None
    na = evaluations.compute([("not_applicable", None, 100)])
    assert na["coverage_pct"] is None and na["result_score"] is None


def test_evaluation_draft_approve_and_read_only(admin, scen):
    sid = scen["id"]
    ev = start(admin, sid)
    assert ev["evaluation_no"].startswith(f"EVL-{workflow.today_local().year}-") and ev["status"] == "draft"
    assert ev["result_score"] is None and ev["coverage_pct"] == 0
    # One draft per scenario
    r = admin.post(f"/api/scenarios/{sid}/evaluations", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "draft_exists"
    # Score must be 1–5 when scored
    bad = save(admin, ev, {"جودة البيانات والتوثيق": {"state": "scored", "score": 7}})
    assert bad.status_code == 422
    r = save(admin, ev, {
        "جودة البيانات والتوثيق": {"state": "scored", "score": 4, "justification": "البطاقة مكتملة"},
        "جودة التصميم التعليمي": {"state": "scored", "score": 2},
        "توفر الملفات المصدرية": {"state": "not_applicable"},
    }, summary="ملخص أولي")
    assert r.status_code == 200, r.text
    ev = r.json()
    assert ev["result_score"] == 3.0 and ev["coverage_pct"] == 22 and ev["partial"]
    s0 = next(s for s in ev["scores"] if s["name_ar"] == "جودة البيانات والتوثيق")
    assert s0["evaluated_by_name"] and s0["evaluated_at"] and s0["level"] == "جيد"
    # Stale version
    assert save(admin, {**ev, "version": ev["version"] - 1}, {}).status_code == 409
    # Approval needs a justification for every rated criterion
    r = admin.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"]})
    assert r.status_code == 422 and "جودة التصميم التعليمي" in r.json()["error"]["message"]
    ev = save(admin, ev, {"جودة التصميم التعليمي": {"state": "scored", "score": 2, "justification": "لا توجد أهداف قابلة للقياس"}}).json()
    past = (workflow.today_local() - dt.timedelta(days=1)).isoformat()
    assert admin.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"], "next_review_date": past}).status_code == 422
    r = admin.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"]})
    assert r.status_code == 200, r.text
    ap = r.json()
    assert ap["status"] == "approved" and ap["is_current"] and ap["result_score"] == 3.0 and ap["next_review_date"]
    # Approved evaluations are read-only
    assert save(admin, ap, {"مستوى الاستخدام": {"state": "scored", "score": 5, "justification": "x"}}).status_code == 409
    # New evaluation copies previous scores; approving it supersedes the old one
    ev2 = start(admin, sid, from_previous=True)
    assert next(s for s in ev2["scores"] if s["name_ar"] == "جودة البيانات والتوثيق")["score"] == 4
    ov = admin.get(f"/api/scenarios/{sid}/evaluations").json()
    assert ov["draft"]["id"] == ev2["id"] and ov["latest"]["id"] == ap["id"] and len(ov["history"]) == 1
    r = admin.post(f"/api/evaluations/{ev2['id']}/approve", json={"version": ev2["version"]})
    assert r.status_code == 200
    ov = admin.get(f"/api/scenarios/{sid}/evaluations").json()
    assert ov["latest"]["id"] == ev2["id"] and len(ov["history"]) == 2
    assert [h["is_current"] for h in ov["history"]] == [True, False]
    # Discard a draft
    ev3 = start(admin, sid, from_previous=False)
    assert all(s["state"] == "not_evaluated" for s in ev3["scores"])
    assert admin.post(f"/api/evaluations/{ev3['id']}/discard", json={"version": ev3["version"]}).status_code == 200
    assert admin.get(f"/api/scenarios/{sid}/evaluations").json()["draft"] is None


def test_criteria_changes_create_versions_and_keep_old_results(admin, make_user, scen):
    sid = scen["id"]
    ev = start(admin, sid)
    ev = save(admin, ev, {"جودة البيانات والتوثيق": {"state": "scored", "score": 5, "justification": "ممتاز"},
                          "مستوى الاستخدام": {"state": "scored", "score": 1, "justification": "لا استخدام"}}).json()
    ap = admin.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"]}).json()
    assert ap["result_score"] == 3.0
    head = make_user("head.ev", ["section_head"])
    cur = admin.get("/api/evaluation-criteria").json()
    new = [{"criterion_id": c["criterion_id"], "name_ar": c["name_ar"], "description": c["description"],
            "weight": c["weight"]} for c in cur["criteria"]]
    new[0]["weight"] = 50  # total now 140
    body = {"expected_set_no": 1, "note": "رفع وزن جودة البيانات", "criteria": new}
    r = admin.put("/api/evaluation-criteria", json=body)
    assert r.status_code == 422 and "100" in r.json()["error"]["message"]
    new = new[:9]  # drop "results data" criterion
    for c, w in zip(new, [50, 5, 5, 5, 5, 5, 5, 5, 5]):
        c["weight"] = w
    new.append({"name_ar": "معيار جديد للسلامة", "description": "وصف", "weight": 0})
    body["criteria"] = new
    assert admin.put("/api/evaluation-criteria", json=body).status_code == 422  # weight 0
    new[-1]["weight"] = 10
    # only administrators (evaluations.criteria) may change criteria
    assert head.put("/api/evaluation-criteria", json=body).status_code == 403
    r = admin.put("/api/evaluation-criteria", json=body)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["current_set_no"] == 2 and len(data["criteria"]) == 10 and len(data["sets"]) == 2
    assert any(c["name_ar"] == "معيار جديد للسلامة" for c in data["criteria"])
    assert not any(c["name_ar"] == "توفر بيانات النتائج والأثر" for c in data["criteria"])
    # stale set number
    assert admin.put("/api/evaluation-criteria", json=body).status_code == 409
    # The approved evaluation keeps set 1 and its frozen result
    old = admin.get(f"/api/evaluations/{ap['id']}").json()
    assert old["set_no"] == 1 and old["result_score"] == 3.0 and len(old["scores"]) == 10
    assert next(s for s in old["scores"] if s["name_ar"] == "جودة البيانات والتوثيق")["weight"] == 10
    # A new evaluation uses set 2 with the new weights
    ev2 = start(admin, sid)
    assert ev2["set_no"] == 2
    ds = next(s for s in ev2["scores"] if s["name_ar"] == "جودة البيانات والتوثيق")
    assert ds["weight"] == 50 and ds["score"] == 5
    assert admin.get("/api/evaluation-criteria/sets/1").json()["criteria"][0]["weight"] == 10
    logs = admin.get("/api/audit-logs", params={"entity_type": "evaluation_criteria"}).json()
    assert logs["total"] >= 1


def test_evaluation_permissions(admin, make_user, scen):
    sid = scen["id"]
    viewer = make_user("viewer.ev", ["viewer"])
    rev = make_user("rev.ev", ["reviewer"])
    prog = make_user("prog.ev", ["programmer"])
    assert viewer.get(f"/api/scenarios/{sid}/evaluations").json()["can_manage"] is False
    assert viewer.post(f"/api/scenarios/{sid}/evaluations", json={}).status_code == 403
    assert rev.post(f"/api/scenarios/{sid}/evaluations", json={}).status_code == 403
    assert prog.get(f"/api/scenarios/{sid}/evaluations").status_code == 404  # not assigned
    # A manager without approve permission can draft but not approve
    role = next(r for r in admin.get("/api/roles").json() if r["code"] == "reviewer")
    r = admin.put("/api/roles/reviewer/permissions", json={"permissions": role["permissions"] + ["evaluations.manage"],
                                                            "version": role["version"]})
    assert r.status_code == 200, r.text
    ev_user = make_user("evaluator.ev", ["reviewer"])
    ev = start(ev_user, sid)
    ev = save(ev_user, ev, {"الجاهزية الفنية": {"state": "scored", "score": 3, "justification": "مقبول"}}).json()
    assert ev_user.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"]}).status_code == 403
    assert admin.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"]}).status_code == 200
    # Archived scenario: no new evaluation
    sc = admin.get(f"/api/scenarios/{sid}").json()
    assert admin.post(f"/api/scenarios/{sid}/archive", json={"version": sc["basic"]["version"]}).status_code == 200
    assert admin.post(f"/api/scenarios/{sid}/evaluations", json={}).status_code == 403


def test_review_date_notifications_and_list(admin, scen, db):
    sid = scen["id"]
    ev = start(admin, sid)
    ev = save(admin, ev, {"الجاهزية الفنية": {"state": "scored", "score": 4, "justification": "جيد"}}).json()
    admin.post(f"/api/evaluations/{ev['id']}/approve", json={"version": ev["version"]})
    lst = admin.get("/api/evaluations").json()
    row = next(i for i in lst["items"] if i["scenario_id"] == sid)
    assert row["result_score"] == 4.0 and row["level"] == "جيد" and row["review_state"] == "scheduled"
    assert lst["summary"]["evaluated"] == 1
    assert admin.get("/api/evaluations", params={"state": "none"}).json()["total"] == 0
    assert admin.get("/api/evaluations", params={"level": 4}).json()["total"] == 1
    db.execute(update(ScenarioEvaluation).where(ScenarioEvaluation.id == ev["id"])
               .values(next_review_date=workflow.today_local() + dt.timedelta(days=5)))
    db.commit()
    res = workflow.run_due_notifications(db, force=True)
    assert res["review_due_soon"] == 1
    assert workflow.run_due_notifications(db, force=True)["review_due_soon"] == 0
    types = [n["type_code"] for n in admin.get("/api/notifications").json()["items"]]
    assert "evaluation_review_due" in types
    assert admin.get("/api/evaluations", params={"review": "due_soon"}).json()["total"] == 1
    db.execute(update(ScenarioEvaluation).where(ScenarioEvaluation.id == ev["id"])
               .values(next_review_date=workflow.today_local() - dt.timedelta(days=1)))
    db.commit()
    assert workflow.run_due_notifications(db, force=True)["review_overdue"] == 1
    assert admin.get("/api/evaluations", params={"review": "overdue"}).json()["total"] == 1


def test_gaps_opportunities_and_recommendation(admin, make_user, scen):
    sid = scen["id"]
    gap_types = opts(admin, "gap_type")
    pr = opts(admin, "priority")
    head = make_user("head.imp", ["section_head"])
    viewer = make_user("viewer.imp", ["viewer"])
    crit = admin.get("/api/evaluation-criteria").json()["criteria"][1]
    r = admin.post(f"/api/scenarios/{sid}/gaps", json={
        "gap_type_id": gap_types["instructional"], "criterion_id": crit["criterion_id"],
        "description": "لا توجد أهداف تدريبية قابلة للقياس", "cause": "غياب تحليل الاحتياجات",
        "impact": "صعوبة قياس النتائج", "severity": "high"})
    assert r.status_code == 201, r.text
    gap = r.json()["gaps"][0]
    assert gap["severity_label"] == "مرتفعة" and gap["criterion"] == crit["name_ar"]
    assert admin.post(f"/api/scenarios/{sid}/gaps", json={"gap_type_id": pr["high"], "description": "xxx",
                                                          "severity": "low"}).status_code == 422  # wrong category
    assert viewer.post(f"/api/scenarios/{sid}/gaps", json={"gap_type_id": gap_types["data"], "description": "xxx",
                                                           "severity": "low"}).status_code == 403
    # Two opportunities for one gap; urgent one notifies other managers once
    body = {"gap_id": gap["id"], "opportunity": "إعداد أهداف قابلة للقياس", "proposed_action": "ورشة مع الخبير",
            "priority_id": pr["urgent"], "responsible": "فريق التصميم", "target_date": "2020-01-01",
            "estimated_cost": "1500.50", "resources": "خبير تصميم"}
    r = admin.post(f"/api/scenarios/{sid}/opportunities", json=body)
    assert r.status_code == 201, r.text
    o1 = r.json()["opportunities"][0]
    assert o1["priority_code"] == "urgent" and o1["overdue"] and o1["estimated_cost"] == 1500.5
    assert any(n["type_code"] == "improvement_urgent" for n in head.get("/api/notifications").json()["items"])
    r = admin.post(f"/api/scenarios/{sid}/opportunities", json={**body, "opportunity": "اختبار قبلي وبعدي",
                                                                "priority_id": pr["medium"], "target_date": None})
    o2 = r.json()["opportunities"][1]
    # 2.0.0-b4: an opportunity is a change request (CHG number); its status changes through actions only
    assert o1["request_no"].startswith("CHG-") and o1["source"] == "evaluation" and o1["status"] == "proposed"
    upd = {**body, "status": "completed", "version": o1["version"]}
    r = admin.put(f"/api/scenarios/{sid}/opportunities/{o1['id']}", json=upd)
    assert r.status_code == 409 and r.json()["error"]["code"] == "status_via_actions"
    upd = {**body, "responsible": "فريق التصميم والمحتوى", "version": o1["version"]}
    r = admin.put(f"/api/scenarios/{sid}/opportunities/{o1['id']}", json=upd)
    assert r.status_code == 200, r.text
    assert admin.put(f"/api/scenarios/{sid}/opportunities/{o1['id']}", json=upd).status_code == 409  # stale
    admin.put("/api/settings/workflow", json={"mode": "off"})
    cid = o1["id"]
    v = admin.get(f"/api/scenarios/{sid}/changes/{cid}").json()["version"]
    v = admin.put(f"/api/scenarios/{sid}/changes/{cid}/study", json={"version": v, "change_size": "minor"}).json()["version"]
    v = admin.post(f"/api/scenarios/{sid}/changes/{cid}/action", json={"version": v, "action": "approve"}).json()["version"]
    v = admin.post(f"/api/scenarios/{sid}/changes/{cid}/action", json={"version": v, "action": "start"}).json()["version"]
    r = admin.post(f"/api/scenarios/{sid}/changes/{cid}/close", json={
        "version": v, "version_label": "1.1", "outcome": "تمت صياغة 6 أهداف قابلة للقياس"})
    assert r.status_code == 200, r.text
    done = next(o for o in admin.get(f"/api/scenarios/{sid}/improvements").json()["opportunities"] if o["id"] == cid)
    assert done["status"] == "completed" and done["completed_on"] and not done["overdue"]
    # Gap in use cannot be removed
    r = admin.post(f"/api/scenarios/{sid}/gaps/{gap['id']}/archive", json={"version": gap["version"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "gap_in_use"
    assert admin.post(f"/api/scenarios/{sid}/opportunities/{o2['id']}/archive",
                      json={"version": o2["version"]}).status_code == 200
    # Final recommendation with history
    other = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو آخر"}).json()
    rec = {"recommendation": "merge", "priority_id": pr["high"], "justification": "تشابه المحتوى",
           "current_version": None}
    assert admin.put(f"/api/scenarios/{sid}/recommendation", json=rec).status_code == 422  # merge target missing
    rec["merge_with_id"] = other["id"]
    r = admin.put(f"/api/scenarios/{sid}/recommendation", json=rec)
    assert r.status_code == 200, r.text
    cur = r.json()["recommendation"]
    assert cur["label"] == "دمج السيناريو مع سيناريو آخر" and "سيناريو آخر" in cur["merge_with"]
    assert admin.put(f"/api/scenarios/{sid}/recommendation", json=rec).status_code == 409  # stale
    r = admin.put(f"/api/scenarios/{sid}/recommendation", json={
        "recommendation": "improve_design", "priority_id": pr["urgent"], "justification": "بعد التقييم",
        "current_version": cur["version"]})
    data = r.json()
    assert data["recommendation"]["recommendation"] == "improve_design" and len(data["recommendation_history"]) == 1
    # Module lists
    lst = head.get("/api/improvements/opportunities").json()
    assert lst["total"] == 1 and lst["counts"]["completed"] == 1 and lst["items"][0]["gap_type"]
    assert head.get("/api/improvements/opportunities", params={"view": "open"}).json()["total"] == 0
    assert head.get("/api/improvements/gaps").json()["items"][0]["opportunities"] == 1
    recs = head.get("/api/improvements/recommendations").json()
    assert recs["total"] == 1 and recs["distribution"] == {"improve_design": 1}
    logs = admin.get("/api/audit-logs", params={"entity_type": "improvement"}).json()  # archive
    chg = admin.get("/api/audit-logs", params={"entity_type": "change_request"}).json()  # 2.0.0-b4: register...close
    assert logs["total"] >= 1 and chg["total"] >= 6
