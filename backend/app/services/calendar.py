"""My calendar (release 2.0.0): the dated items of the scenarios the user may see, read-only, from live data.

Kinds: meeting (meeting_date), phase_end (planned_end of a plan phase), desired_date (requesting entity's desired
date of a design request not yet in service), deferral_review (review date of a deferred request), assignment_due
(due date of an open assignment: the user's own, or any visible one for assignments.manage holders) and
evaluation_review (next review date of the current evaluation).
Scope = access.visibility_filter (same as the registry); archived and demo scenarios are excluded; archived
records are excluded. `mine=True` keeps only items the user is involved in (registrar, meeting author, phase
responsible / author, assignee, evaluation author).
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.development import ScenarioMeeting, ScenarioPlan, ScenarioPlanPhase
from app.models.evaluation import ImprovementOpportunity as CR
from app.models.evaluation import ScenarioEvaluation
from app.models.lifecycle import ScenarioRequest
from app.models.scenario import Scenario
from app.models.workflow import Assignment
from app.security.deps import CurrentUser
from app.services import access

KINDS = ("meeting", "phase_end", "desired_date", "deferral_review", "assignment_due", "evaluation_review")
MEETING_AR = {"request": "اجتماع الطلب", "developers": "اجتماع المطورين", "requirements_approval": "اعتماد المتطلبات",
              "acceptance_test": "اختبار القبول", "other": "اجتماع"}
OPEN_ASSIGNMENT = ("new", "in_progress", "returned", "submitted")
MAX_DAYS = 400


def _range(date_from: date | None, date_to: date | None) -> tuple[date, date]:
    from app.services.workflow import today_local
    t = today_local()
    start = date_from or t.replace(day=1)
    end = date_to or ((start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1))
    if end < start or (end - start).days > MAX_DAYS:
        raise AppError(f"نطاق التاريخ غير صحيح (حتى {MAX_DAYS} يوما).", code="invalid_range", status_code=422)
    return start, end


def items(db: Session, cu: CurrentUser, date_from: date | None = None, date_to: date | None = None,
          mine: bool = False) -> dict:
    start, end = _range(date_from, date_to)
    scen = {s.id: s for s in db.scalars(select(Scenario).where(
        Scenario.archived_at.is_(None), Scenario.is_demo.is_(False), access.visibility_filter(cu)))}
    ids = list(scen)
    out: list[dict] = []
    me = cu.id

    def add(kind, d, s, title, tab, involved, detail=None, **extra):
        if mine and not involved:
            return
        out.append({"date": d.isoformat(), "kind": kind, "title": title, "detail": detail, "scenario_id": str(s.id),
                    "reference_no": s.reference_no, "scenario_name": s.name_ar,
                    "link": f"#/scenario?id={s.id}&tab={tab}", "mine": bool(involved), **extra})

    if ids:
        dead_cr = set(db.scalars(select(CR.id).where(CR.status.in_(("completed", "rejected", "cancelled")))))
        for m in db.scalars(select(ScenarioMeeting).where(
                ScenarioMeeting.scenario_id.in_(ids), ScenarioMeeting.archived_at.is_(None),
                ScenarioMeeting.meeting_date.between(start, end))):
            s = scen[m.scenario_id]
            add("meeting", m.meeting_date, s, MEETING_AR.get(m.meeting_type, "اجتماع"), "development",
                me in (m.created_by, s.created_by), m.subject, status=m.status, meeting_type=m.meeting_type)
        q = (select(ScenarioPlanPhase, ScenarioPlan.scenario_id, ScenarioPlan.change_req_id)
             .join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
             .where(ScenarioPlan.scenario_id.in_(ids), ScenarioPlan.archived_at.is_(None),
                    ScenarioPlanPhase.archived_at.is_(None), ScenarioPlanPhase.planned_end.between(start, end)))
        for p, sid, cr_id in db.execute(q):
            if cr_id in dead_cr and p.test_result is None:
                continue
            s = scen[sid]
            add("phase_end", p.planned_end, s, "نهاية مرحلة مخططة", "development", me in (p.responsible_id, p.created_by),
                p.name, status=p.test_result or "untested")
        for r in db.scalars(select(ScenarioRequest).where(ScenarioRequest.scenario_id.in_(ids))):
            s = scen[r.scenario_id]
            if r.desired_date and start <= r.desired_date <= end and s.lifecycle_stage not in ("in_service", "rejected", "cancelled"):
                add("desired_date", r.desired_date, s, "التاريخ المرغوب للجهة الطالبة", "request", me == s.created_by,
                    status=s.lifecycle_stage)
            if r.review_date and start <= r.review_date <= end and s.lifecycle_stage == "deferred":
                add("deferral_review", r.review_date, s, "مراجعة الطلب المؤجل", "request",
                    me in (s.created_by, r.decided_by), status=s.lifecycle_stage)
        aq = select(Assignment).where(Assignment.scenario_id.in_(ids), Assignment.archived_at.is_(None),
                                      Assignment.status.in_(OPEN_ASSIGNMENT), Assignment.due_date.between(start, end))
        if not cu.has("assignments.manage"):
            aq = aq.where(Assignment.assignee_id == me)
        for a in db.scalars(aq):
            add("assignment_due", a.due_date, scen[a.scenario_id], "موعد التكليف", "basic",
                a.assignee_id == me, a.assignment_no, status=a.status, assignment_no=a.assignment_no)
        for ev in db.scalars(select(ScenarioEvaluation).where(
                ScenarioEvaluation.scenario_id.in_(ids), ScenarioEvaluation.is_current.is_(True),
                ScenarioEvaluation.archived_at.is_(None), ScenarioEvaluation.next_review_date.between(start, end))):
            add("evaluation_review", ev.next_review_date, scen[ev.scenario_id], "مراجعة التقييم",
                "evaluation", me == ev.created_by, ev.evaluation_no, status=ev.status)
    out.sort(key=lambda x: (x["date"], x["kind"], x["reference_no"] or ""))
    return {"from": start.isoformat(), "to": end.isoformat(), "kinds": list(KINDS), "count": len(out), "items": out}
