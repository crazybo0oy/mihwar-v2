"""Process analytics (release 2.0.0, batch 5): the request pipeline across processes 1-3.

One read-only source for the pipeline dashboard section, the six process KPIs, the six process reports and the
process notifications. Like `analytics.dataset`, nothing is stored or cached: every figure is read from the live
tables (scenarios, scenario_requests, plans/phases, meetings, handovers, change requests, SRS documents) at request
time, limited to the scenarios the user may see. Missing values stay None ("غير متوفر"), never zero.

Definitions (also documented in docs/FUNCTIONAL_REQUIREMENTS.md and the KPI formulas):
- awaiting decision: lifecycle stage new_request or under_study.
- overdue phase: planned_end < today and no passing test (pass / pass_with_notes), on a live context (the scenario
  is not rejected / cancelled, and the change request - if any - is not closed / rejected / cancelled).
- phase completed on time: passing test, completion date (actual_end, else test_date) <= planned_end.
- open change request: proposed, under_study, approved, in_progress, deferred (changes.OPEN).
- acceptance first-time pass: per context (first development or one change request), the earliest closed
  acceptance-test meeting that no correction record replaces has an accepting result.
"""
from collections import Counter, defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.development import ScenarioHandover, ScenarioMeeting, ScenarioPlan, ScenarioPlanPhase
from app.models.evaluation import ImprovementOpportunity as CR
from app.models.identity import User
from app.models.lifecycle import ScenarioRequest
from app.models.organization import Department, ReferenceData
from app.models.scenario import LIFECYCLE_STAGES, Scenario, ScenarioAdministrative
from app.models.srs import SrsDocument
from app.security.deps import CurrentUser
from app.services import access

STAGE_AR = {"new_request": "طلب جديد", "under_study": "قيد الدراسة", "approved_for_execution": "معتمد للتنفيذ",
            "in_development": "قيد التطوير", "acceptance": "اختبار القبول", "in_service": "في الخدمة",
            "rejected": "مرفوض", "deferred": "مؤجل", "cancelled": "ملغى"}
AWAITING = ("new_request", "under_study")
ACTIVE_REQUEST = ("new_request", "under_study", "approved_for_execution", "in_development", "acceptance")
DEAD_STAGES = ("rejected", "cancelled")
PASSED = ("pass", "pass_with_notes")
ACCEPTED = ("accepted", "accepted_with_notes")
CR_DEAD = ("completed", "rejected", "cancelled")
CR_OPEN = ("proposed", "under_study", "approved", "in_progress", "deferred")
MEETING_AR = {"request": "اجتماع الطلب", "developers": "اجتماع المطورين", "requirements_approval": "اعتماد المتطلبات",
              "acceptance_test": "اختبار القبول", "other": "أخرى"}
RESULT_AR = {"accepted": "معتمد", "accepted_with_notes": "معتمد بملاحظات", "rejected": "غير معتمد"}
TEST_AR = {"pass": "ناجح", "pass_with_notes": "ناجح بملاحظات", "fail": "غير ناجح"}
DECISION_AR = {"approved": "معتمد", "rejected": "مرفوض", "deferred": "مؤجل"}
FIRST_DEV = "التطوير الأول"
DECISION_ALERT_KEY = "request_decision_alert_days"
DECISION_ALERT_DEFAULT = 7


def today() -> date:
    from app.services.workflow import today_local
    return today_local()


def local_date(dt: datetime | None) -> date | None:
    return dt.astimezone(ZoneInfo(get_settings().display_timezone)).date() if dt else None


def days(a: date | None, b: date | None) -> int | None:
    return max(0, (b - a).days) if a and b else None


def _refs(db: Session) -> dict:
    return {r.id: r for r in db.scalars(select(ReferenceData))}


def scenarios(db: Session, cu: CurrentUser, f: dict | None = None) -> list[dict]:
    """Visible, non-archived scenarios (requests included) with request data. Filters: date_from / date_to (on the
    request date, else the card date), stage, requesting_id, request_priority_id, scenario_id."""
    f = {k: v for k, v in (f or {}).items() if v not in (None, "", [])}
    A, R = ScenarioAdministrative, ScenarioRequest
    q = (select(Scenario, A.requesting_entity_id, R).outerjoin(A, A.scenario_id == Scenario.id)
         .outerjoin(R, R.scenario_id == Scenario.id)
         .where(Scenario.archived_at.is_(None), access.visibility_filter(cu)))
    when = func.coalesce(R.request_date, Scenario.created_on, func.date(Scenario.created_at))
    if f.get("date_from"):
        q = q.where(when >= f["date_from"])
    if f.get("date_to"):
        q = q.where(when <= f["date_to"])
    if f.get("stage"):
        q = q.where(Scenario.lifecycle_stage == f["stage"])
    if f.get("requesting_id"):
        q = q.where(A.requesting_entity_id == f["requesting_id"])
    if f.get("request_priority_id"):
        q = q.where(Scenario.priority_id == f["request_priority_id"])
    if f.get("scenario_id"):
        q = q.where(Scenario.id == f["scenario_id"])
    refs = _refs(db)
    t = today()
    out = []
    for s, ent, req in db.execute(q.order_by(Scenario.reference_no)):
        request_date = (req.request_date if req and req.request_date else None) or \
            (local_date(s.created_at) if s.origin == "request" else None)
        decided = local_date(req.decided_at) if req else None
        out.append({
            "id": s.id, "reference_no": s.reference_no, "name_ar": s.name_ar, "origin": s.origin,
            "stage": s.lifecycle_stage, "stage_label": STAGE_AR.get(s.lifecycle_stage, s.lifecycle_stage),
            "requesting_id": ent, "requesting": refs[ent].name_ar if ent in refs else None,
            "priority": refs[s.priority_id].name_ar if s.priority_id in refs else None,
            "priority_rank": refs[s.priority_id].sort_order if s.priority_id in refs else None,
            "request_date": request_date, "desired_date": req.desired_date if req else None,
            "decision": req.decision if req else None, "decided_on": decided,
            "decision_days": days(request_date, decided) if req and req.decision else None,
            "waiting_days": days(request_date, t) if s.lifecycle_stage in AWAITING else None,
            "self_approved": bool(req and req.self_approved), "self_approval_reason": req.self_approval_reason if req else None,
            "decided_by": req.decided_by if req else None, "sod_mode": req.sod_mode if req else None,
            "created_by": s.created_by, "is_demo": s.is_demo,
        })
    return out


def _ids(rows):
    return [r["id"] for r in rows]


def change_requests(db: Session, ids: list) -> list[CR]:
    if not ids:
        return []
    return list(db.scalars(select(CR).where(CR.scenario_id.in_(ids), CR.archived_at.is_(None))
                           .order_by(CR.created_at)))


def phases(db: Session, ids: list, crs: dict | None = None, stages: dict | None = None) -> list[dict]:
    """Plan phases of the given scenarios (first development and change requests) with derived flags."""
    if not ids:
        return []
    t = today()
    q = (select(ScenarioPlanPhase, ScenarioPlan.scenario_id, ScenarioPlan.change_req_id)
         .join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
         .where(ScenarioPlan.scenario_id.in_(ids), ScenarioPlan.archived_at.is_(None),
                ScenarioPlanPhase.archived_at.is_(None))
         .order_by(ScenarioPlan.scenario_id, ScenarioPlanPhase.sort_order))
    out = []
    for p, sid, cr_id in db.execute(q):
        cr = (crs or {}).get(cr_id)
        live = (stages or {}).get(sid) not in DEAD_STAGES and not (cr is not None and cr.status in CR_DEAD)
        passed = p.test_result in PASSED
        done_on = (p.actual_end or p.test_date) if passed else None
        out.append({
            "id": p.id, "scenario_id": sid, "change_req_id": cr_id, "name": p.name, "planned_end": p.planned_end,
            "actual_end": p.actual_end, "test_result": p.test_result, "test_date": p.test_date,
            "responsible_id": p.responsible_id, "created_by": p.created_by, "passed": passed,
            "overdue": bool(live and p.planned_end and p.planned_end < t and not passed),
            "days_late": (t - p.planned_end).days if live and p.planned_end and p.planned_end < t and not passed else None,
            "on_time": bool(passed and p.planned_end and done_on and done_on <= p.planned_end),
            # counted in the on-time KPI: finished (passing test) or already due
            "due": bool(p.planned_end and (passed or (live and p.planned_end < t))),
        })
    return out


def meetings(db: Session, ids: list) -> list[ScenarioMeeting]:
    if not ids:
        return []
    return list(db.scalars(select(ScenarioMeeting).where(ScenarioMeeting.scenario_id.in_(ids),
                                                         ScenarioMeeting.archived_at.is_(None))
                           .order_by(ScenarioMeeting.meeting_date, ScenarioMeeting.created_at)))


def effective_acceptance(mtgs: list[ScenarioMeeting]) -> dict:
    """(scenario_id, change_req_id) -> closed acceptance-test meetings not replaced by a correction, oldest first."""
    replaced = {m.replaces_id for m in mtgs if m.replaces_id}
    out = defaultdict(list)
    for m in mtgs:
        if m.meeting_type == "acceptance_test" and m.status == "closed" and m.result and m.id not in replaced:
            out[(m.scenario_id, m.change_req_id)].append(m)
    for v in out.values():
        v.sort(key=lambda m: (m.meeting_date, m.closed_at or m.created_at))
    return out


def handovers(db: Session, ids: list) -> list[ScenarioHandover]:
    if not ids:
        return []
    return list(db.scalars(select(ScenarioHandover).where(ScenarioHandover.scenario_id.in_(ids),
                                                          ScenarioHandover.archived_at.is_(None))
                           .order_by(ScenarioHandover.handover_date)))


def srs_docs(db: Session, ids: list) -> list[SrsDocument]:
    if not ids:
        return []
    return list(db.scalars(select(SrsDocument).where(SrsDocument.scenario_id.in_(ids), SrsDocument.archived_at.is_(None))
                           .order_by(SrsDocument.version_no)))


def names(db: Session) -> dict:
    return {u.id: u.full_name for u in db.scalars(select(User))}


def departments(db: Session) -> dict:
    return {d.id: d.name_ar for d in db.scalars(select(Department))}


def cr_close_days(cr: CR) -> int | None:
    return days(local_date(cr.created_at), local_date(cr.closed_at)) if cr.status == "completed" else None


# ------------------------------------------------------------------ KPIs
def kpi_values(db: Session, cu: CurrentUser, f: dict | None = None) -> dict[str, tuple]:
    """code -> (numerator, denominator, value) for the six process KPIs (2.0.0). 2.1.0: optional period `f`."""
    rows = scenarios(db, cu, f)
    ids = _ids(rows)
    out = {}
    dec = [r["decision_days"] for r in rows if r["origin"] == "request" and r["decision_days"] is not None]
    out["request_decision_days"] = (sum(dec), len(dec), sum(dec) / len(dec) if dec else None)
    first_handover = {}
    for h in handovers(db, ids):
        if h.change_req_id is None:
            first_handover.setdefault(h.scenario_id, h.handover_date)
    ho = [days(r["decided_on"], first_handover[r["id"]]) for r in rows
          if r["decision"] == "approved" and r["decided_on"] and r["id"] in first_handover]
    out["approval_handover_days"] = (sum(ho), len(ho), sum(ho) / len(ho) if ho else None)
    crs = change_requests(db, ids)
    ph = phases(db, ids, {c.id: c for c in crs}, {r["id"]: r["stage"] for r in rows})
    due = [p for p in ph if p["due"]]
    on = sum(1 for p in due if p["on_time"])
    out["phases_on_time"] = (on, len(due), on * 100 / len(due) if due else None)
    acc = effective_acceptance(meetings(db, ids))
    first_ok = sum(1 for v in acc.values() if v[0].result in ACCEPTED)
    out["acceptance_first_pass"] = (first_ok, len(acc), first_ok * 100 / len(acc) if acc else None)
    for size in ("minor", "major"):
        d = [x for c in crs if c.change_size == size and (x := cr_close_days(c)) is not None]
        out[f"change_close_{size}"] = (sum(d), len(d), sum(d) / len(d) if d else None)
    return out


# ------------------------------------------------------------------ dashboard
def dashboard(db: Session, cu: CurrentUser, limit: int = 10) -> dict:
    rows = scenarios(db, cu)
    ids = _ids(rows)
    by_id = {r["id"]: r for r in rows}
    stage_count = Counter(r["stage"] for r in rows)
    crs = change_requests(db, ids)
    ph = phases(db, ids, {c.id: c for c in crs}, {r["id"]: r["stage"] for r in rows})
    cr_no = {c.id: c.request_no for c in crs}
    overdue = sorted((p for p in ph if p["overdue"]), key=lambda p: -p["days_late"])
    awaiting = sorted((r for r in rows if r["stage"] in AWAITING),
                      key=lambda r: (-(r["waiting_days"] or 0), r["reference_no"]))
    open_crs = [c for c in crs if c.status in CR_OPEN]
    from app.services.changes import SIZES, STATUS
    by_entity = Counter(r["requesting"] or "غير محدد" for r in rows
                        if r["origin"] == "request" and r["stage"] in ACTIVE_REQUEST)
    alert = decision_alert_days(db)
    return {
        "stages": [{"key": s, "label": STAGE_AR[s], "value": stage_count.get(s, 0)} for s in LIFECYCLE_STAGES],
        "awaiting_decision": {
            "count": len(awaiting), "alert_days": alert,
            "over_alert": sum(1 for r in awaiting if (r["waiting_days"] or 0) > alert),
            "items": [{"id": str(r["id"]), "reference_no": r["reference_no"], "name_ar": r["name_ar"],
                       "stage": r["stage"], "stage_label": r["stage_label"], "requesting": r["requesting"],
                       "priority": r["priority"], "request_date": _iso(r["request_date"]),
                       "waiting_days": r["waiting_days"]} for r in awaiting[:limit]]},
        "overdue_phases": {
            "count": len(overdue),
            "items": [{"scenario_id": str(p["scenario_id"]), "reference_no": by_id[p["scenario_id"]]["reference_no"],
                       "name_ar": by_id[p["scenario_id"]]["name_ar"], "phase": p["name"],
                       "context": cr_no.get(p["change_req_id"]) or FIRST_DEV,
                       "planned_end": _iso(p["planned_end"]), "days_late": p["days_late"]} for p in overdue[:limit]]},
        "open_changes": {
            "count": len(open_crs),
            "by_status": [{"key": k, "label": STATUS[k], "value": n}
                          for k in CR_OPEN if (n := sum(1 for c in open_crs if c.status == k))],
            "by_size": [{"key": k, "label": lbl, "value": n} for k, lbl in
                        (("minor", SIZES["minor"]), ("major", SIZES["major"]), (None, "لم يحدد بعد"))
                        if (n := sum(1 for c in open_crs if c.change_size == k))]},
        "by_entity": [{"label": k, "value": v} for k, v in sorted(by_entity.items(), key=lambda x: -x[1])],
    }


def _iso(d):
    return d.isoformat() if d else None


# ------------------------------------------------------------------ settings
def decision_alert_days(db: Session) -> int:
    from app.models.system import SystemSetting
    v = db.scalar(select(SystemSetting.value).where(SystemSetting.key == DECISION_ALERT_KEY))
    try:
        n = int(v)
    except (TypeError, ValueError):
        return DECISION_ALERT_DEFAULT
    return n if 1 <= n <= 365 else DECISION_ALERT_DEFAULT


def set_decision_alert_days(db: Session, n: int, cu: CurrentUser, ip: str | None) -> int:
    from app.models.system import SystemSetting
    from app.services import audit
    row = db.get(SystemSetting, DECISION_ALERT_KEY)
    before = row.value if row else None
    if row is None:
        row = SystemSetting(key=DECISION_ALERT_KEY, value=str(n), value_type="int", group_code="workflow",
                            label_ar="تنبيه الطلبات بانتظار القرار بعد (يوم)", is_public=False)
        db.add(row)
    row.value, row.updated_by = str(n), cu.id
    if before != str(n):
        audit.record(db, "settings_change", user=cu.user, ip=ip, entity_type="system_settings",
                     entity_label="تنبيه الطلبات بانتظار القرار", changes={DECISION_ALERT_KEY: {"from": before, "to": str(n)}})
    return n


# ------------------------------------------------------------------ notifications (once per item)
def run_notifications(db: Session) -> dict:
    """Phase overdue (responsible + plan author) and request awaiting a decision longer than the setting (users with
    requests.approve). Each item is notified once: an existing notification of the same type for the same entity
    suppresses a repeat, so no new columns are needed."""
    from app.models.system import Notification
    from app.services.notifications import notify
    from app.services.workflow import users_with
    sent = {(t, e) for t, e in db.execute(select(Notification.type_code, Notification.entity_id).where(
        Notification.type_code.in_(("phase_overdue", "request_awaiting_decision"))))}
    t = today()
    n_phase = n_req = 0
    stages = dict(db.execute(select(Scenario.id, Scenario.lifecycle_stage).where(Scenario.archived_at.is_(None))).all())
    crs = {c.id: c for c in db.scalars(select(CR).where(CR.archived_at.is_(None), CR.status.in_(CR_DEAD)))}
    for p in phases(db, list(stages), crs, stages):
        if not p["overdue"] or ("phase_overdue", str(p["id"])) in sent:
            continue
        s = db.get(Scenario, p["scenario_id"])
        for uid in {p["responsible_id"], p["created_by"]} - {None}:
            notify(db, uid, "phase_overdue", "مرحلة متأخرة عن موعدها: " + s.name_ar[:150],
                   f"{p['name'][:150]} – الموعد المخطط {p['planned_end'].isoformat()} ولم تختبر بنجاح.",
                   link=f"#/scenario?id={s.id}&tab=development", entity_type="plan_phase", entity_id=p["id"])
        n_phase += 1
    alert = decision_alert_days(db)
    approvers = None
    for s, req in db.execute(select(Scenario, ScenarioRequest).outerjoin(
            ScenarioRequest, ScenarioRequest.scenario_id == Scenario.id).where(
            Scenario.archived_at.is_(None), Scenario.lifecycle_stage.in_(AWAITING))):
        start = (req.request_date if req and req.request_date else None) or local_date(s.created_at)
        if (t - start).days <= alert or ("request_awaiting_decision", str(s.id)) in sent:
            continue
        approvers = approvers if approvers is not None else users_with(db, "requests.approve")
        for u in approvers:
            notify(db, u.id, "request_awaiting_decision", "طلب ينتظر القرار: " + s.name_ar[:150],
                   f"{s.reference_no} – مضى {(t - start).days} يوما منذ تاريخ الطلب {start.isoformat()} دون قرار.",
                   link=f"#/scenario?id={s.id}&tab=request", entity_type="scenario", entity_id=s.id)
        n_req += 1
    return {"phase_overdue": n_phase, "request_awaiting_decision": n_req}


def notify_acceptance_result(db: Session, s: Scenario, m: ScenarioMeeting, cu: CurrentUser) -> None:
    """Acceptance-test result recorded: tell the users who approve requests (head of section), except the recorder."""
    from app.services.notifications import notify
    from app.services.workflow import users_with
    for u in users_with(db, "requests.approve"):
        if u.id != cu.id:
            notify(db, u.id, "acceptance_result", f"نتيجة اختبار القبول ({RESULT_AR.get(m.result, m.result)}): "
                   + s.name_ar[:150], f"{s.reference_no} – اجتماع {m.meeting_date.isoformat()}.",
                   link=f"#/scenario?id={s.id}&tab=development", entity_type="scenario_meeting", entity_id=m.id)

