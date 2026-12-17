"""Change & improvement requests (2.0.0 batch 4 = process 3). Table: improvement_opportunities (historical name).

Statuses change ONLY through the actions below; every change is written to change_req_history (append-only) and
to the audit log. A change request never changes the scenario's lifecycle stage.

  register                       -> proposed                                [changes.manage]
  proposed    --start_study-->      under_study  (also: saving the study)   [changes.manage]
  under_study --approve------>      approved     (size required, SoD rule)  [changes.approve]
  under_study --reject / defer->    rejected / deferred (reason required)   [changes.approve]
  deferred    --resume------->      under_study                             [changes.approve]
  approved    --start-------->      in_progress  (also: first plan/phase)   [changes.manage]
  in_progress --close-------->      completed                               [changes.manage]
  proposed/under_study/deferred/approved/in_progress --cancel--> cancelled (reason)  [changes.approve]

Minor vs major (owner-approved process 3):
- major: a new SRS version linked to the request (change_req_id) approved against a closed requirements-approval
  meeting linked to the request (b3 rules), and a closed acceptance-test meeting linked to the request with result
  accepted / accepted_with_notes. Both are required before closing.
- minor: skips the SRS and acceptance steps. Requests migrated from 2.0.0-b3 with no size are treated as minor.
- both: plan phases linked to the request; every linked phase must be tested and not failed before closing.
Closing writes a scenario_versions row (source=change), updates scenario_version + last_update_date of the
technical tab (auto-derived, no tab version bump), optionally records a hand-over linked to the request.

Where: cards in service or inventory cards (origin = inventory), not archived. Change-request records are process
records outside the approved-card lock (data_status). Development records (meetings, plan, SRS) of an inventory
card are allowed only when linked to an approved / in-progress change request.

Separation of duties: same setting as design requests (sod_request_approval). "Self" = the approver registered
the request or wrote its impact study. off: flagged; warn (default): written reason + flag; enforce: refused.
"""
from datetime import date

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.models.base import utcnow
from app.models.development import ScenarioHandover, ScenarioMeeting, ScenarioPlan, ScenarioPlanPhase, ScenarioVersion
from app.models.evaluation import ChangeRequestHistory, ImprovementOpportunity, ScenarioGap, ScenarioRecommendation
from app.models.identity import User
from app.models.organization import Department, ReferenceData
from app.models.scenario import Attachment, Scenario, ScenarioTechnical
from app.models.srs import SrsDocument
from app.security.deps import CurrentUser
from app.services import access, audit
from app.services.counters import lock_counter
from app.services.lifecycle import _lock, sod_mode
from app.services.notifications import notify

CR = ImprovementOpportunity
STATUS = {"proposed": "مسجل", "under_study": "دراسة الأثر", "approved": "معتمد للتنفيذ", "in_progress": "قيد التنفيذ",
          "completed": "مغلق (منفذ)", "deferred": "مؤجل", "rejected": "مرفوض", "cancelled": "ملغى"}
SOURCES = {"evaluation": "التقييم", "requesting_entity": "الجهة الطالبة", "internal": "داخلي"}
TYPES = {"bug_fix": "إصلاح خلل", "content_update": "تحديث المحتوى", "design_improvement": "تحسين التصميم",
         "technical_update": "تحديث فني", "requirements_change": "تغيير المتطلبات", "other": "أخرى"}
SIZES = {"minor": "بسيط", "major": "جوهري"}
OPEN = ("proposed", "under_study", "approved", "in_progress", "deferred")
FINAL = ("completed", "rejected", "cancelled")
EDITABLE = ("proposed", "under_study", "deferred", "approved", "in_progress")
STUDY_STATUSES = ("proposed", "under_study")
EXEC = ("approved", "in_progress")
ACCEPTED = ("accepted", "accepted_with_notes")

# action -> (from statuses, to status, permission, reason required)
TRANSITIONS: dict[str, tuple[tuple[str, ...], str, str, bool]] = {
    "start_study": (("proposed",), "under_study", "changes.manage", False),
    "approve": (("under_study",), "approved", "changes.approve", False),
    "reject": (("under_study",), "rejected", "changes.approve", True),
    "defer": (("under_study",), "deferred", "changes.approve", True),
    "resume": (("deferred",), "under_study", "changes.approve", False),
    "start": (("approved",), "in_progress", "changes.manage", False),
    "cancel": (OPEN, "cancelled", "changes.approve", True),
}
DECISION_OF = {"approve": "approved", "reject": "rejected", "defer": "deferred"}
REC_TO_TYPE = {"update_content": "content_update", "improve_design": "design_improvement",
               "improve_technical": "technical_update", "redevelop": "requirements_change"}
FIELDS = ("source", "requesting_entity_id", "change_type", "opportunity", "justification", "proposed_action",
          "priority_id", "gap_id", "responsible", "target_date", "attachment_id")
STUDY_FIELDS = ("change_size", "impact_summary", "impact_objectives", "impact_srs", "impact_storyboard",
                "impact_devices", "estimated_cost", "est_duration_days", "resources")


def _invalid(msg: str, code: str = "validation_error") -> AppError:
    return AppError(msg, code=code, status_code=422)


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def _plain(v):
    if isinstance(v, date):
        return v.isoformat()
    if v is not None and not isinstance(v, (str, int, float, bool)):
        return str(v)
    return v


def _today():
    from app.services.workflow import today_local
    return today_local()


def _need(cu: CurrentUser, perm: str) -> None:
    if not cu.has(perm):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")


def _check_version(current: int, sent: int) -> None:
    if current != sent:
        raise Conflict("تم تعديل طلب التعديل من مستخدم آخر. يرجى التحديث وإعادة المحاولة.", code="version_conflict")


def is_major(cr: CR) -> bool:
    return cr.change_size == "major"


def allowed_on(s: Scenario) -> bool:
    """Change requests are registered on cards in service or on inventory cards (never on design requests)."""
    return s.archived_at is None and (s.origin == "inventory" or s.lifecycle_stage == "in_service")


def next_change_no(db: Session, demo: bool = False) -> str:
    year = _today().year
    c = lock_counter(db, f"{'demo_' if demo else ''}change:{year}")
    c.last_value += 1
    db.flush()
    return f"{'DEMO-' if demo else ''}CHG-{year}-{c.last_value:04d}"


def get_cr(db: Session, s: Scenario, cr_id) -> CR:
    cr = db.get(CR, cr_id) if cr_id else None
    if cr is None or cr.scenario_id != s.id or cr.archived_at is not None:
        raise NotFound("طلب التعديل غير موجود.")
    return cr


def _history(db: Session, cr: CR, frm, to: str, action: str, cu: CurrentUser | None, reason=None) -> None:
    db.add(ChangeRequestHistory(change_req_id=cr.id, from_status=frm, to_status=to, action=action, reason=reason,
                                user_id=cu.id if cu else None))


def _set_status(db: Session, s: Scenario, cr: CR, target: str, action: str, cu: CurrentUser, ip, reason=None,
                extra: dict | None = None) -> None:
    frm = cr.status
    cr.status, cr.updated_by = target, cu.id
    _history(db, cr, frm, target, action, cu, reason)
    audit.record(db, f"change_{action}", user=cu.user, ip=ip, entity_type="change_request", entity_id=cr.id,
                 entity_label=f"{cr.request_no} – {_label(s)}",
                 changes={"status": {"from": frm, "to": target}, **({"reason": reason} if reason else {}),
                          **(extra or {})})


def _lock_cr(db: Session, s: Scenario, cr: CR) -> None:
    _lock(db, s)
    db.refresh(cr, with_for_update=True)


# ------------------------------------------------------------------ validation of request fields
def _ref(db: Session, category: str, ref_id, current=None) -> ReferenceData:
    r = db.get(ReferenceData, ref_id) if ref_id else None
    if r is None or r.category != category or (not r.is_active and ref_id != current):
        raise _invalid("قيمة غير صالحة في القائمة المرجعية.")
    return r


def _values(db: Session, s: Scenario, data, current: CR | None = None) -> dict:
    vals = {k: v for k, v in data.model_dump(exclude={"version"}).items() if k in FIELDS}
    _ref(db, "priority", vals["priority_id"], current.priority_id if current else None)
    if vals.get("source") == "requesting_entity" and not vals.get("requesting_entity_id"):
        raise _invalid("اختر الجهة الطالبة للتعديل.", "entity_required")
    if vals.get("requesting_entity_id"):
        _ref(db, "entity", vals["requesting_entity_id"], current.requesting_entity_id if current else None)
    if vals.get("gap_id"):
        g = db.get(ScenarioGap, vals["gap_id"])
        if g is None or g.scenario_id != s.id or g.archived_at is not None:
            raise NotFound("السجل غير موجود.")
    if vals.get("attachment_id"):
        a = db.get(Attachment, vals["attachment_id"])
        if a is None or a.scenario_id != s.id or (a.archived_at is not None and
                                                  (current is None or current.attachment_id != a.id)):
            raise _invalid("المرفق المختار غير موجود في مرفقات هذا السيناريو.")
    return vals


def _legacy(data) -> dict:
    """Fields of the pre-2.0.0-b4 opportunities form (API compatibility)."""
    fields = type(data).model_fields
    return {k: getattr(data, k) for k in ("estimated_cost", "resources", "outcome", "evidence") if k in fields}


def _ensure_scenario(cu: CurrentUser, s: Scenario) -> None:
    access.ensure_view(cu, s)
    if s.archived_at is not None:
        raise Forbidden("لا يمكن التعديل على سيناريو مؤرشف. استعده أولا.")


# ------------------------------------------------------------------ register / edit
def register(db: Session, s: Scenario, data, cu: CurrentUser, ip, *, demo=False, recommendation_id=None,
             note: str | None = None) -> CR:
    _need(cu, "changes.manage")
    _ensure_scenario(cu, s)
    if not allowed_on(s):
        raise Conflict("طلب التعديل يسجل على سيناريو في الخدمة أو سيناريو قائم (حصر)، لا على طلب تصميم لم يسلم.",
                       code="change_not_allowed")
    _lock(db, s)
    status = getattr(data, "status", None)
    if status not in (None, "proposed"):
        raise Conflict("يسجل طلب التعديل بحالة \"مسجل\"، وتتغير حالته عبر إجراءاته فقط.", code="status_via_actions")
    vals = _values(db, s, data)
    vals.setdefault("source", "evaluation" if vals.get("gap_id") else "internal")
    vals.update(_legacy(data))
    cr = CR(scenario_id=s.id, status="proposed", request_no=next_change_no(db, demo), recommendation_id=recommendation_id,
            created_by=cu.id, updated_by=cu.id, is_demo=demo, **vals)
    db.add(cr)
    db.flush()
    _history(db, cr, None, "proposed", "register", cu, note)
    audit.record(db, "change_register", user=cu.user, ip=ip, entity_type="change_request", entity_id=cr.id,
                 entity_label=f"{cr.request_no} – {_label(s)}",
                 changes={"request_no": cr.request_no, "source": cr.source, "change_type": cr.change_type,
                          "description": cr.opportunity[:200], **({"from": note} if note else {})})
    _maybe_urgent(db, s, cr, cu)
    db.commit()
    return cr


def update_request(db: Session, s: Scenario, cr_id, data, cu: CurrentUser, ip) -> CR:
    _need(cu, "changes.manage")
    _ensure_scenario(cu, s)
    cr = get_cr(db, s, cr_id)
    _lock_cr(db, s, cr)
    _check_version(cr.version, data.version)
    status = getattr(data, "status", None)
    if status is not None and status != cr.status:
        raise Conflict("تتغير حالة طلب التعديل عبر إجراءاته فقط (دراسة، قرار، تنفيذ، إغلاق).",
                       code="status_via_actions")
    if cr.status not in EDITABLE:
        raise Conflict("طلب التعديل مغلق ولا يعدل.", code="change_closed")
    vals = _values(db, s, data, cr)
    vals.update(_legacy(data))
    before = {k: _plain(getattr(cr, k)) for k in vals}
    for k, v in vals.items():
        setattr(cr, k, v)
    cr.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, {k: _plain(getattr(cr, k)) for k in vals})
    if changes:
        audit.record(db, "change_update", user=cu.user, ip=ip, entity_type="change_request", entity_id=cr.id,
                     entity_label=f"{cr.request_no} – {_label(s)}", changes=changes)
    _maybe_urgent(db, s, cr, cu)
    db.commit()
    return cr


def save_study(db: Session, s: Scenario, cr_id, data, cu: CurrentUser, ip) -> CR:
    _need(cu, "changes.manage")
    _ensure_scenario(cu, s)
    cr = get_cr(db, s, cr_id)
    _lock_cr(db, s, cr)
    _check_version(cr.version, data.version)
    if cr.status not in STUDY_STATUSES:
        raise Conflict("دراسة الأثر تعدل قبل القرار فقط (مسجل أو دراسة الأثر).", code="study_locked")
    vals = data.model_dump(exclude={"version"})
    before = {k: _plain(getattr(cr, k)) for k in STUDY_FIELDS}
    for k in STUDY_FIELDS:
        setattr(cr, k, vals[k])
    cr.study_by, cr.study_date, cr.updated_by = cu.id, _today(), cu.id
    changes = audit.diff(before, {k: _plain(getattr(cr, k)) for k in STUDY_FIELDS})
    if cr.status == "proposed":
        _set_status(db, s, cr, "under_study", "start_study", cu, ip)
    db.flush()
    if changes:
        audit.record(db, "change_study", user=cu.user, ip=ip, entity_type="change_request", entity_id=cr.id,
                     entity_label=f"{cr.request_no} – {_label(s)}", changes=changes)
    db.commit()
    return cr


def is_self(cr: CR, cu: CurrentUser) -> bool:
    return cu.id in {cr.created_by, cr.study_by} - {None}


# ------------------------------------------------------------------ actions
def act(db: Session, s: Scenario, cr_id, data, cu: CurrentUser, ip) -> CR:
    action = data.action
    sources, target, perm, need_reason = TRANSITIONS[action]
    _need(cu, perm)
    _ensure_scenario(cu, s)
    cr = get_cr(db, s, cr_id)
    _lock_cr(db, s, cr)
    _check_version(cr.version, data.version)
    if cr.status not in sources:
        raise Conflict("لا يمكن تنفيذ هذا الإجراء في الحالة الحالية لطلب التعديل.", code="invalid_transition")
    reason = (data.reason or "").strip() or None
    if need_reason and not reason:
        raise AppError("السبب مطلوب لهذا الإجراء.", code="reason_required", status_code=422)
    extra: dict = {}
    if action == "approve":
        size = data.change_size or cr.change_size
        if size is None:
            raise _invalid("حدد حجم التعديل (بسيط أو جوهري) قبل الاعتماد.", "size_required")
        if size != cr.change_size:
            extra["change_size"] = {"from": cr.change_size, "to": size}
            cr.change_size = size
        mode = sod_mode(db)
        self_ = is_self(cr, cu)
        sar = (data.self_approval_reason or "").strip() or None
        if self_ and mode == "enforce":
            raise Forbidden("فصل المهام مفعل: لا يجوز لمن سجل طلب التعديل أو درس أثره أن يعتمده.", code="sod_enforced")
        if self_ and mode == "warn" and (not sar or len(sar) < 5):
            raise Conflict("أنت من سجل طلب التعديل أو درس أثره. اكتب سند الاعتماد الذاتي للمتابعة.",
                           code="self_approval_reason_required")
        cr.self_approved, cr.self_appr_reason, cr.sod_mode = self_, sar if self_ else None, mode
        extra.update({"self_approved": self_, "sod_mode": mode, **({"self_approval_reason": sar} if self_ and sar else {})})
        if data.priority_id and data.priority_id != cr.priority_id:
            _ref(db, "priority", data.priority_id)
            extra["priority"] = {"from": str(cr.priority_id), "to": str(data.priority_id)}
            cr.priority_id = data.priority_id
    if action in DECISION_OF:
        cr.decision, cr.decision_reason, cr.decided_by, cr.decided_at = DECISION_OF[action], reason, cu.id, utcnow()
        if action != "approve":
            cr.self_approved, cr.self_appr_reason, cr.sod_mode = False, None, None
    elif action == "resume":
        cr.decision = None
    _set_status(db, s, cr, target, action, cu, ip, reason, extra)
    db.flush()
    if action in DECISION_OF:
        _notify_decision(db, s, cr, cu)
    db.commit()
    return cr


def _notify_decision(db: Session, s: Scenario, cr: CR, cu: CurrentUser) -> None:
    """The registrar (and the study author) learn the decision, unless they took it themselves."""
    title = {"approved": "اعتماد طلب التعديل ", "rejected": "رفض طلب التعديل ",
             "deferred": "تأجيل طلب التعديل "}[cr.decision] + (cr.request_no or "")
    for uid in {cr.created_by, cr.study_by} - {None, cu.id}:
        notify(db, uid, "change_decision", title, s.name_ar[:300], link=f"#/scenario?id={s.id}&tab=improvements",
               entity_type="change_request", entity_id=cr.id)


def _maybe_urgent(db: Session, s: Scenario, cr: CR, cu: CurrentUser) -> None:
    pr = db.get(ReferenceData, cr.priority_id)
    if pr is None or pr.code != "urgent" or cr.urgent_sent_at is not None or cr.status in FINAL:
        return
    from app.services.workflow import users_with
    for u in users_with(db, "changes.manage", "improvements.manage"):
        if u.id != cu.id:
            notify(db, u.id, "improvement_urgent", "طلب تعديل عاجل: " + s.name_ar[:150], cr.opportunity[:300],
                   link=f"#/scenario?id={s.id}&tab=improvements", entity_type="improvement", entity_id=cr.id)
    cr.urgent_sent_at = utcnow()


def start_if_approved(db: Session, s: Scenario, cr: CR, cu: CurrentUser, ip, why: str) -> None:
    """First plan / phase of an approved request starts its execution (no commit here)."""
    if cr.status == "approved":
        _set_status(db, s, cr, "in_progress", "start", cu, ip, why)


# ------------------------------------------------------------------ links with development records
def ensure_linkable(db: Session, s: Scenario, cr: CR, kind: str) -> None:
    """kind: meeting:<type> | plan | test | srs. Raises when the request's status / size does not allow it."""
    if kind.startswith("meeting:"):
        mtype = kind.split(":", 1)[1]
        if mtype in ("requirements_approval", "acceptance_test") and not is_major(cr):
            raise Conflict("اجتماعا اعتماد المتطلبات واختبار القبول لطلبات التعديل الجوهرية فقط.",
                           code="major_only")
        allowed = ("in_progress",) if mtype == "acceptance_test" else ("under_study",) + EXEC
        if cr.status not in allowed:
            raise Conflict("لا يمكن تسجيل هذا الاجتماع في الحالة الحالية لطلب التعديل.", code="invalid_change_status")
        return
    if kind == "srs":
        if not is_major(cr):
            raise Conflict("وثيقة المتطلبات الجديدة لطلبات التعديل الجوهرية فقط.", code="major_only")
        if cr.status not in EXEC:
            raise Conflict("وثيقة المتطلبات تتاح بعد اعتماد طلب التعديل.", code="invalid_change_status")
        return
    allowed = ("in_progress",) if kind == "test" else EXEC
    if cr.status not in allowed:
        raise Conflict("الخطة واختبار المراحل تتاح بعد اعتماد طلب التعديل.", code="invalid_change_status")


def flags(cr: CR | None) -> dict:
    """What the linked development / SRS views may offer for this request."""
    if cr is None:
        return {}
    major = is_major(cr)
    return {"meetings": cr.status in ("under_study",) + EXEC, "plan": cr.status in EXEC, "test": cr.status == "in_progress",
            "srs": major and cr.status in EXEC, "acceptance": major and cr.status == "in_progress",
            "req_approval": major and cr.status in ("under_study",) + EXEC}


def active_for_uploads(db: Session, s: Scenario) -> bool:
    return bool(db.scalar(select(CR.id).where(CR.scenario_id == s.id, CR.archived_at.is_(None),
                                              CR.status.in_(OPEN)).limit(1)))


def accepted_meeting(db: Session, s: Scenario, cr: CR) -> ScenarioMeeting | None:
    from app.services.development import accepted_meeting as acc
    return acc(db, s, cr.id)


def approved_srs(db: Session, cr: CR) -> SrsDocument | None:
    return db.scalar(select(SrsDocument).where(SrsDocument.change_req_id == cr.id, SrsDocument.archived_at.is_(None),
                                               SrsDocument.status.in_(("approved", "superseded")))
                     .order_by(SrsDocument.version_no.desc()).limit(1))


def _phases(db: Session, cr: CR) -> list[ScenarioPlanPhase]:
    return list(db.scalars(select(ScenarioPlanPhase).join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
                           .where(ScenarioPlan.change_req_id == cr.id, ScenarioPlan.archived_at.is_(None),
                                  ScenarioPlanPhase.archived_at.is_(None))))


def readiness(db: Session, s: Scenario, cr: CR) -> dict:
    phases = _phases(db, cr)
    untested = [p.name for p in phases if not p.test_result]
    failed = [p.name for p in phases if p.test_result == "fail"]
    out = {"phases": len(phases), "untested": untested, "failed": failed, "major": is_major(cr)}
    if is_major(cr):
        d = approved_srs(db, cr)
        m = accepted_meeting(db, s, cr)
        out.update(srs_approved=d is not None, srs_version=d.version_no if d else None, acceptance_ok=m is not None)
    out["ready"] = not untested and not failed and (not is_major(cr) or (out["srs_approved"] and out["acceptance_ok"]))
    return out


# ------------------------------------------------------------------ close
def close(db: Session, s: Scenario, cr_id, data, cu: CurrentUser, ip) -> CR:
    _need(cu, "changes.manage")
    _ensure_scenario(cu, s)
    cr = get_cr(db, s, cr_id)
    _lock_cr(db, s, cr)
    _check_version(cr.version, data.version)
    if cr.status != "in_progress":
        raise Conflict("يغلق طلب التعديل وهو قيد التنفيذ فقط.", code="invalid_transition")
    r = readiness(db, s, cr)
    if r["untested"] or r["failed"]:
        raise Conflict("كل مراحل خطة التعديل يجب أن تختبر بنتيجة ناجحة قبل الإغلاق.", code="phases_not_passed")
    if r["major"] and not r["srs_approved"]:
        raise Conflict("التعديل الجوهري يتطلب إصدارا معتمدا من وثيقة المتطلبات مرتبطا بالطلب قبل الإغلاق.",
                       code="srs_required")
    if r["major"] and not r["acceptance_ok"]:
        raise Conflict("التعديل الجوهري يتطلب اجتماع اختبار قبول مغلقا بنتيجة \"معتمد\" مرتبطا بالطلب.",
                       code="acceptance_required")
    label = data.version_label.strip()
    if db.scalar(select(ScenarioVersion.id).where(ScenarioVersion.scenario_id == s.id,
                                                  ScenarioVersion.version_label == label,
                                                  ScenarioVersion.archived_at.is_(None))):
        raise Conflict("رقم الإصدار مسجل مسبقا لهذا السيناريو.", code="version_exists")
    from app.services.development import _attachment
    att = _attachment(db, s, data.attachment_id)
    released = data.released_on or (data.handover.handover_date if data.handover else None) or _today()
    h = None
    extra: dict = {}
    if data.handover is not None:
        hv = data.handover
        dept = db.get(Department, hv.receiving_dept_id)
        if dept is None or dept.archived_at is not None or not dept.is_active:
            raise _invalid("القسم المستلم غير موجود أو غير نشط.")
        minutes = _attachment(db, s, hv.minutes_att_id)
        acc = accepted_meeting(db, s, cr) if is_major(cr) else None
        h = ScenarioHandover(scenario_id=s.id, change_req_id=cr.id, version_label=label,
                             acceptance_mtg_id=acc.id if acc else None, created_by=cu.id, updated_by=cu.id,
                             **hv.model_dump())
        db.add(h)
        db.flush()
        extra["handover"] = {"receiving_dept": dept.name_ar, "receiver_name": h.receiver_name,
                             "handover_date": h.handover_date.isoformat(),
                             **({"minutes": minutes.original_name, "minutes_sha256": minutes.sha256} if minutes else {})}
    db.add(ScenarioVersion(scenario_id=s.id, version_label=label, released_on=released, source="change",
                           change_req_id=cr.id, handover_id=h.id if h else None,
                           summary=f"{cr.request_no}: {cr.opportunity[:400]}", created_by=cu.id, updated_by=cu.id))
    tech = db.get(ScenarioTechnical, s.id)
    before_ver = tech.scenario_version if tech else None
    if tech is None:
        db.add(ScenarioTechnical(scenario_id=s.id, scenario_version=label, last_update_date=released,
                                 created_by=cu.id, updated_by=cu.id))
    else:  # auto-derived values: no tab version bump (open forms stay valid)
        db.execute(update(ScenarioTechnical).where(ScenarioTechnical.scenario_id == s.id)
                   .values(scenario_version=label, last_update_date=released, updated_by=cu.id, updated_at=utcnow())
                   .execution_options(synchronize_session=False))
        set_committed_value(tech, "scenario_version", label)
        set_committed_value(tech, "last_update_date", released)
    cr.outcome, cr.evidence = data.outcome, data.evidence
    if att is not None:
        cr.attachment_id = att.id
    cr.completed_on, cr.closed_version, cr.closed_by, cr.closed_at = released, label, cu.id, utcnow()
    _set_status(db, s, cr, "completed", "close", cu, ip, None,
                {"version_label": label, "scenario_version": {"from": before_ver, "to": label},
                 "last_update_date": released.isoformat(), "size": cr.change_size, **extra,
                 **({"srs_version": r.get("srs_version")} if r["major"] else {})})
    db.flush()
    if h is not None:
        from app.services.reminders import on_handover
        on_handover(db, s, h, cu)
    db.commit()
    return cr


# ------------------------------------------------------------------ from evaluation (IMP-20)
def from_evaluation(db: Session, s: Scenario, data, cu: CurrentUser, ip) -> CR:
    from app.schemas.changes import ChangeIn
    if bool(data.gap_id) == bool(data.recommendation_id):
        raise _invalid("اختر فجوة أو توصية واحدة لإنشاء طلب التعديل منها.")
    rec_id = None
    if data.gap_id:
        g = db.get(ScenarioGap, data.gap_id)
        if g is None or g.scenario_id != s.id or g.archived_at is not None:
            raise NotFound("الفجوة غير موجودة.")
        body = {"opportunity": g.description, "justification": "\n".join(x for x in (g.cause, g.impact) if x) or None,
                "gap_id": g.id, "change_type": "other"}
        prio = data.priority_id
        note = "فجوة تقييم"
    else:
        r = db.get(ScenarioRecommendation, data.recommendation_id)
        if r is None or r.scenario_id != s.id:
            raise NotFound("التوصية غير موجودة.")
        from app.services.improvements import RECOMMENDATION
        body = {"opportunity": RECOMMENDATION[r.recommendation], "justification": r.justification,
                "change_type": REC_TO_TYPE.get(r.recommendation, "other")}
        prio = data.priority_id or r.priority_id
        rec_id = r.id
        note = "التوصية النهائية للتقييم"
    if prio is None:
        prio = db.scalar(select(ReferenceData.id).where(ReferenceData.category == "priority",
                                                        ReferenceData.code == "medium"))
    payload = ChangeIn(source="evaluation", priority_id=prio, **body)
    return register(db, s, payload, cu, ip, recommendation_id=rec_id, note=note)


# ------------------------------------------------------------------ read model
def _names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}


def out(cr: CR, refs: dict, names: dict) -> dict:
    pr = refs.get(cr.priority_id)
    ent = refs.get(cr.requesting_entity_id)
    return {"request_no": cr.request_no, "source": cr.source, "source_label": SOURCES.get(cr.source),
            "requesting_entity_id": _plain(cr.requesting_entity_id), "requesting_entity": ent.name_ar if ent else None,
            "change_type": cr.change_type, "change_type_label": TYPES.get(cr.change_type),
            "change_size": cr.change_size, "change_size_label": SIZES.get(cr.change_size),
            "justification": cr.justification, "recommendation_id": _plain(cr.recommendation_id),
            **{k: getattr(cr, k) for k in ("impact_summary", "impact_objectives", "impact_srs", "impact_storyboard",
                                           "impact_devices", "est_duration_days", "decision", "decision_reason",
                                           "self_approved", "sod_mode", "closed_version")},
            "self_approval_reason": cr.self_appr_reason,
            "study_by_name": names.get(cr.study_by), "study_date": _plain(cr.study_date),
            "decided_by_name": names.get(cr.decided_by), "decided_at": _plain(cr.decided_at),
            "closed_by_name": names.get(cr.closed_by), "closed_at": _plain(cr.closed_at),
            "created_by_name": names.get(cr.created_by), "created_at": _plain(cr.created_at),
            "priority": pr.name_ar if pr else None}


def history(db: Session, cr: CR) -> list[dict]:
    rows = db.execute(select(ChangeRequestHistory, User.full_name)
                      .outerjoin(User, User.id == ChangeRequestHistory.user_id)
                      .where(ChangeRequestHistory.change_req_id == cr.id)
                      .order_by(ChangeRequestHistory.occurred_at.desc())).all()
    return [{"action": h.action, "from_status": h.from_status, "to_status": h.to_status, "reason": h.reason,
             "user_name": n, "occurred_at": h.occurred_at.isoformat()} for h, n in rows]


def actions(cu: CurrentUser, s: Scenario, cr: CR) -> dict:
    live = s.archived_at is None
    a = {k: live and cr.status in src and cu.has(perm) for k, (src, _t, perm, _r) in TRANSITIONS.items()}
    a["edit"] = live and cr.status in EDITABLE and cu.has("changes.manage")
    a["study"] = live and cr.status in STUDY_STATUSES and cu.has("changes.manage")
    a["close"] = live and cr.status == "in_progress" and cu.has("changes.manage")
    return a


def detail(db: Session, s: Scenario, cr: CR, cu: CurrentUser) -> dict:
    from app.services.improvements import opp_out
    refs = {r.id: r for r in db.scalars(select(ReferenceData).where(
        ReferenceData.id.in_({x for x in (cr.priority_id, cr.requesting_entity_id) if x})))}
    names = _names(db, {cr.created_by, cr.study_by, cr.decided_by, cr.closed_by, cr.updated_by})
    att = {}
    if cr.attachment_id:
        a = db.get(Attachment, cr.attachment_id)
        att = {a.id: a.original_name} if a else {}
    base = opp_out(cr, refs, {}, names, att, _today())
    versions = [{"version_label": v.version_label, "released_on": _plain(v.released_on), "handover_id": _plain(v.handover_id)}
                for v in db.scalars(select(ScenarioVersion).where(ScenarioVersion.change_req_id == cr.id))]
    h = db.scalar(select(ScenarioHandover).where(ScenarioHandover.change_req_id == cr.id,
                                                 ScenarioHandover.archived_at.is_(None)))
    return {**base, **out(cr, refs, names), "history": history(db, cr), "actions": actions(cu, s, cr),
            "flags": flags(cr), "readiness": readiness(db, s, cr), "versions": versions,
            "handover": ({"handover_date": _plain(h.handover_date), "receiver_name": h.receiver_name,
                          "receiving_dept": db.get(Department, h.receiving_dept_id).name_ar} if h else None),
            "sod": {"mode": sod_mode(db), "is_self": is_self(cr, cu)}}


def card_info(db: Session, s: Scenario, cu: CurrentUser) -> dict:
    open_major = db.scalar(select(CR.request_no).where(CR.scenario_id == s.id, CR.archived_at.is_(None),
                                                      CR.change_size == "major", CR.status.in_(EXEC)).limit(1))
    return {"allowed": allowed_on(s), "can_register": allowed_on(s) and cu.has("changes.manage")
            and access.can_view(cu, s), "can_approve": cu.has("changes.approve"), "open_major": open_major,
            "statuses": STATUS, "sources": SOURCES, "types": TYPES, "sizes": SIZES}


def count_by_status(db: Session, s: Scenario) -> dict:
    return dict(db.execute(select(CR.status, func.count()).where(CR.scenario_id == s.id, CR.archived_at.is_(None))
                           .group_by(CR.status)).all())
