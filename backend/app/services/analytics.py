"""Analytics dataset shared by the dashboard, KPIs and reports (phase 5).

`dataset()` returns one flat dict per visible, non-archived scenario, built from the live tables
in a fixed number of queries (plus the completeness calculation). Nothing here is stored or cached,
so every number on the dashboard, KPI page and reports reflects the database at request time.
Missing values stay None; the UI shows "غير متوفر" / "غير محدد" rather than zero.
"""
import uuid
from collections import Counter, defaultdict
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.evaluation import ImprovementOpportunity, ScenarioEvaluation, ScenarioRecommendation
from app.models.identity import User
from app.models.organization import ReferenceData
from app.models.scenario import (
    Attachment, Scenario, ScenarioAdministrative, ScenarioCourse, ScenarioDesign, ScenarioDevice,
    ScenarioImpactRecord, ScenarioObjective, ScenarioResults, ScenarioTechnical, ScenarioTraining,
    ScenarioUsageRecord,
)
from app.models.workflow import Approval, Assignment
from app.security.deps import CurrentUser
from app.services import access, completeness

ACTIVE = {"active"}
INACTIVE = {"inactive", "out_of_service", "suspended"}
IN_DEV = {"in_development", "in_testing"}
NEEDS_DEV_RECS = {"update_content", "improve_design", "improve_technical", "redevelop"}
DATA_STATUS_AR = {"not_started": "لم يبدأ", "in_progress": "جاري الإدخال", "pending_review": "بانتظار المراجعة",
                  "returned": "معاد للتعديل", "approved": "معتمد"}
UNSET = "غير محدد"


def _by_scenario(db, model, ids):
    return {r.scenario_id: r for r in db.scalars(select(model).where(model.scenario_id.in_(ids)))} if ids else {}


def _children(db, model, ids, label_col=None):
    out = defaultdict(list)
    if ids:
        for r in db.scalars(select(model).where(model.scenario_id.in_(ids)).order_by(model.sort_order)):
            out[r.scenario_id].append(r)
    return out


def dataset(db: Session, cu: CurrentUser, f: dict | None = None, *, with_completeness: bool = True,
            include_requests: bool = False) -> list[dict]:
    """Rows for visible current scenarios, after the dashboard/report filters in `f`.

    2.0.0: design requests that are not (yet) approved for execution - lifecycle stages new_request,
    under_study, rejected, deferred, cancelled - are excluded by default, so the 14 KPIs, the dashboard and
    the 23 reports keep measuring the scenario registry exactly as before (inventory values unchanged).
    """
    from app.services.lifecycle import REQUEST_STAGES
    f = {k: v for k, v in (f or {}).items() if v not in (None, "", [])}
    q = select(Scenario).where(Scenario.archived_at.is_(None), access.visibility_filter(cu))
    if not include_requests:
        q = q.where(Scenario.lifecycle_stage.not_in(REQUEST_STAGES))
    if f.get("date_from"):
        q = q.where(func.coalesce(Scenario.created_on, func.date(Scenario.created_at)) >= f["date_from"])
    if f.get("date_to"):
        q = q.where(func.coalesce(Scenario.created_on, func.date(Scenario.created_at)) <= f["date_to"])
    if f.get("category_id"):
        q = q.where(Scenario.main_category_id == f["category_id"])
    if f.get("status_id"):
        q = q.where(Scenario.operational_status_id == f["status_id"])
    if f.get("data_status"):
        q = q.where(Scenario.data_status == f["data_status"])
    if f.get("scenario_id"):
        q = q.where(Scenario.id == f["scenario_id"])
    scen = list(db.scalars(q.order_by(Scenario.reference_no)))
    ids = [s.id for s in scen]
    adm = _by_scenario(db, ScenarioAdministrative, ids)
    tec = _by_scenario(db, ScenarioTechnical, ids)
    des = _by_scenario(db, ScenarioDesign, ids)
    trn = _by_scenario(db, ScenarioTraining, ids)
    res = _by_scenario(db, ScenarioResults, ids)
    courses = _children(db, ScenarioCourse, ids)
    objectives = _children(db, ScenarioObjective, ids)
    devices = _children(db, ScenarioDevice, ids)
    refs = {r.id: r for r in db.scalars(select(ReferenceData))}

    def ref(i):
        return refs[i].name_ar if i in refs else None

    def code(i):
        return refs[i].code if i in refs else None

    usage = {}
    if ids:
        R = ScenarioUsageRecord
        for sid, n, sess, trainees, hours, last in db.execute(
                select(R.scenario_id, func.count(R.id), func.sum(R.sessions_count), func.sum(R.trainees_count),
                       func.sum(R.training_hours), func.max(R.period_end))
                .where(R.scenario_id.in_(ids), R.archived_at.is_(None)).group_by(R.scenario_id)):
            usage[sid] = (n, sess, trainees, float(hours) if hours is not None else None, last)
    impacts = Counter()
    if ids:
        for sid, kind in db.execute(select(ScenarioImpactRecord.scenario_id, ScenarioImpactRecord.record_kind)
                                    .where(ScenarioImpactRecord.scenario_id.in_(ids),
                                           ScenarioImpactRecord.archived_at.is_(None))):
            if kind in ("outcome", "impact"):
                impacts[sid] += 1
    evals = {e.scenario_id: e for e in db.scalars(select(ScenarioEvaluation).where(
        ScenarioEvaluation.scenario_id.in_(ids), ScenarioEvaluation.is_current.is_(True),
        ScenarioEvaluation.archived_at.is_(None)))} if ids else {}
    recs = {r.scenario_id: r for r in db.scalars(select(ScenarioRecommendation).where(
        ScenarioRecommendation.scenario_id.in_(ids), ScenarioRecommendation.archived_at.is_(None)))} if ids else {}
    opps = defaultdict(list)
    if ids:
        for o in db.scalars(select(ImprovementOpportunity).where(ImprovementOpportunity.scenario_id.in_(ids),
                                                                  ImprovementOpportunity.archived_at.is_(None))):
            opps[o.scenario_id].append(o)
    assignees = defaultdict(set)
    if ids:
        for sid, uid in db.execute(select(Assignment.scenario_id, Assignment.assignee_id).where(
                Assignment.scenario_id.in_(ids), Assignment.archived_at.is_(None), Assignment.status != "cancelled")):
            assignees[sid].add(uid)
    names = {u.id: u.full_name for u in db.scalars(select(User))}
    approvals = {}
    if ids:
        for sid, at in db.execute(select(Approval.scenario_id, func.max(Approval.approved_at))
                                  .where(Approval.scenario_id.in_(ids), Approval.revoked_at.is_(None))
                                  .group_by(Approval.scenario_id)):
            approvals[sid] = at
    att_count = dict(db.execute(select(Attachment.scenario_id, func.count()).where(
        Attachment.scenario_id.in_(ids), Attachment.archived_at.is_(None)).group_by(Attachment.scenario_id)).all()) \
        if ids else {}
    prio_rank = {r.code: r.sort_order for r in refs.values() if r.category == "priority"}

    rows = []
    for s in scen:
        a, t, d, tr, r = adm.get(s.id), tec.get(s.id), des.get(s.id), trn.get(s.id), res.get(s.id)
        ev, rec = evals.get(s.id), recs.get(s.id)
        u = usage.get(s.id)
        year = (s.dev_end_date or s.created_on or s.created_at.date()).year
        open_opps = [o for o in opps[s.id] if o.status in ("proposed", "approved", "in_progress", "deferred")]
        top_opp = min(open_opps, key=lambda o: refs[o.priority_id].sort_order) if open_opps else None
        row = {
            "id": str(s.id), "reference_no": s.reference_no, "name_ar": s.name_ar, "name_en": s.name_en,
            "is_demo": s.is_demo, "created_at": s.created_at, "created_on": s.created_on,
            "category": ref(s.main_category_id), "category_id": s.main_category_id,
            "sub_category": ref(s.sub_category_id), "training_type": ref(s.training_type_id), "virtual_type": ref(s.virtual_type_id),
            "status": ref(s.operational_status_id), "status_code": code(s.operational_status_id),
            "status_id": s.operational_status_id, "data_status": s.data_status,
            "data_status_label": DATA_STATUS_AR.get(s.data_status), "dev_year": year,
            "first_run_date": s.first_run_date,
            "beneficiary": ref(a.beneficiary_entity_id) if a else None,
            "beneficiary_id": a.beneficiary_entity_id if a else None,
            "requesting": ref(a.requesting_entity_id) if a else None,
            "development_type": a.development_type if a else None,
            "developer_entity": a.developer_entity if a else None,
            "owner_name": a.owner_name if a else None,
            "estimated_cost": float(a.estimated_cost) if a and a.estimated_cost is not None else None,
            "actual_cost": float(a.actual_cost) if a and a.actual_cost is not None else None,
            "technology": ref(t.technology_id) if t else None, "technology_id": t.technology_id if t else None,
            "engine": ref(t.engine_id) if t else None, "engine_version": t.engine_version if t else None,
            "supported_os": t.supported_os if t else None, "required_devices": t.required_devices if t else None,
            "headset_type": t.headset_type if t else None, "min_specs": t.min_specs if t else None,
            "recommended_specs": t.recommended_specs if t else None,
            "devices_available": t.devices_available if t else None,
            "has_source_files": t.has_source_files if t else None,
            "source_location": t.source_location if t else None,
            "has_code_repository": t.has_code_repository if t else None,
            "has_technical_docs": t.has_technical_docs if t else None,
            "has_operation_manual": t.has_operation_manual if t else None,
            "has_maintenance_manual": t.has_maintenance_manual if t else None,
            "backup_status": t.backup_status if t else None, "license_status": t.license_status if t else None,
            "has_measurable_objectives": d.has_measurable_objectives if d else None,
            "target_group": ref(tr.target_group_id) if tr else None,
            "duration_hours": float(tr.duration_hours) if tr and tr.duration_hours is not None else None,
            "courses": [ref(c.course_id) or c.course_text for c in courses[s.id] if (c.course_id or c.course_text)],
            "objectives": [o.objective_text for o in objectives[s.id]],
            "objectives_measurable": sum(1 for o in objectives[s.id] if o.is_measurable),
            "devices": [f"{ref(x.device_id) or x.device_text}" + (f" ×{x.quantity}" if x.quantity else "")
                        for x in devices[s.id]],
            "has_assessment": r.has_assessment if r else None,
            "assessment_tool_type": r.assessment_tool_type if r else None,
            "has_pre_test": r.has_pre_test if r else None, "has_post_test": r.has_post_test if r else None,
            "assessed_count": r.assessed_count if r else None,
            "pre_test_avg": float(r.pre_test_avg) if r and r.pre_test_avg is not None else None,
            "post_test_avg": float(r.post_test_avg) if r and r.post_test_avg is not None else None,
            "pass_rate": float(r.pass_rate) if r and r.pass_rate is not None else None,
            "objectives_rate": float(r.objectives_rate) if r and r.objectives_rate is not None else None,
            "trainee_satisfaction": float(r.trainee_satisfaction) if r and r.trainee_satisfaction is not None else None,
            "usage_records": u[0] if u else 0, "sessions_total": u[1] if u else None,
            "trainees_total": u[2] if u else None, "hours_total": u[3] if u else None,
            "last_used": u[4] if u else None,
            "results_measured": bool(impacts[s.id]) or bool(r and (r.pass_rate is not None or
                                                                    r.post_test_avg is not None)),
            "impact_records": impacts[s.id],
            "eval_score": float(ev.result_score) if ev and ev.result_score is not None else None,
            "eval_coverage": ev.coverage_pct if ev else None, "eval_no": ev.evaluation_no if ev else None,
            "eval_approved_at": ev.approved_at if ev else None,
            "next_review_date": ev.next_review_date if ev else None,
            "recommendation": rec.recommendation if rec else None,
            "dev_priority": ref(rec.priority_id) if rec else None,
            "dev_priority_code": code(rec.priority_id) if rec else None,
            "dev_priority_id": rec.priority_id if rec else None,
            "dev_priority_rank": prio_rank.get(code(rec.priority_id)) if rec else None,
            "open_opportunities": len(open_opps), "opportunities": len(opps[s.id]),
            "top_opportunity_priority": refs[top_opp.priority_id].name_ar if top_opp else None,
            "assignees": sorted(names.get(x, "") for x in assignees[s.id]),
            "assignee_ids": assignees[s.id],
            "approved_at": approvals.get(s.id) if s.data_status == "approved" else None,
            "attachments": att_count.get(s.id, 0),
        }
        rows.append(row)
    # Filters that need joined values
    if f.get("beneficiary_id"):
        rows = [r for r in rows if str(r["beneficiary_id"]) == str(f["beneficiary_id"])]
    if f.get("technology_id"):
        rows = [r for r in rows if str(r["technology_id"]) == str(f["technology_id"])]
    if f.get("priority_id"):
        rows = [r for r in rows if str(r["dev_priority_id"]) == str(f["priority_id"])]
    if f.get("assignee_id"):
        rows = [r for r in rows if any(str(x) == str(f["assignee_id"]) for x in r["assignee_ids"])]
    if with_completeness and rows:
        by_id = {s.id: s for s in scen}
        for row in rows:
            c = completeness.compute(db, by_id[uuid.UUID(row["id"])])
            row["completeness"] = c["overall_pct"]
            row["verified"] = c["verified_pct"]
            row["answered"], row["applicable"] = c["answered"], c["applicable"]
            row["missing"] = [f"{completeness.SECTION_LABELS[m['section']]}: {m['label']}" for m in c["missing"]]
            row["section_pct"] = {k: v["pct"] for k, v in c["sections"].items()}
    return rows


def pct(n: int, d: int) -> int | None:
    return round(n * 100 / d) if d else None


def distribution(rows: list[dict], key: str, order: list | None = None) -> list[dict]:
    c = Counter((r.get(key) if r.get(key) not in (None, "") else UNSET) for r in rows)
    items = [{"label": str(k), "value": v} for k, v in c.items()]
    if order:
        items.sort(key=lambda x: order.index(x["label"]) if x["label"] in order else len(order))
    else:
        items.sort(key=lambda x: (x["label"] == UNSET, -x["value"]))
    return items


def today() -> date:
    from app.services.workflow import today_local
    return today_local()
