"""Scenario development (2.0.0 batch 2 = process 2, without SRS): meetings, project plan + phase tests, handover,
version log, and the automatic lifecycle steps.

Automation (each step logged in scenario_stage_history + audit log):
  approved_for_execution --(plan saved / first phase / developers meeting)--> in_development   (dev_start)
  approved_for_execution|in_development --(acceptance-test meeting recorded)--> acceptance     (acceptance)
  acceptance --(acceptance meeting closed with result "rejected")--> in_development             (accept_fail)
  in_development|acceptance --(handover)--> in_service                                           (handover)
Handover requires a closed acceptance-test meeting with result accepted / accepted_with_notes that has not been
replaced. Without it, a user holding requests.approve may override with a written reason (recorded).

Rules (owner decisions, security review):
- Plan = phases only. A phase's test result is recorded by the logged-in user (tested_by) and NEVER by the user
  set as the phase's responsible person (no self-testing).
- Signed minutes (attachment) are mandatory to close requirements-approval and acceptance-test meetings.
- A closed meeting is locked (no edit, no archive). Corrections = a new meeting with replaces_id -> original.
- Attachments referenced by a closed meeting, a tested phase or a handover cannot be archived.
- These records are process records: NOT blocked by the approved-card lock (data_status), and they do not
  touch data-collection workflow or completeness. Archived scenarios stay read-only.
"""
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.models.base import utcnow
from app.models.development import (
    ScenarioHandover, ScenarioMeeting, ScenarioPlan, ScenarioPlanPhase, ScenarioVersion,
)
from app.models.identity import User
from app.models.organization import Department, ReferenceData
from app.models.scenario import Attachment, Scenario, ScenarioTechnical
from app.security.deps import CurrentUser
from app.services import audit
from app.services.notifications import notify
from app.services.lifecycle import _lock, _set_stage, record_history

DEV_STAGES = ("approved_for_execution", "in_development", "acceptance")
MEETING_STAGES = DEV_STAGES + ("in_service",)
SHOW_STAGES = MEETING_STAGES
ACCEPTED = ("accepted", "accepted_with_notes")
DEV_PERMS = ("development.manage", "phases.test", "acceptance.record")
MEETING_FIELDS = ("meeting_type", "meeting_date", "subject", "attendees", "entity_rep_name", "entity_rep_role",
                  "decisions", "minutes_att_id")
PHASE_FIELDS = ("name", "deliverable", "planned_start", "planned_end", "actual_start", "actual_end",
                "responsible_id", "notes", "attachment_id")


def _invalid(msg: str, code: str = "invalid") -> AppError:
    return AppError(msg, code=code, status_code=422)


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def _plain(v):
    if isinstance(v, date):
        return v.isoformat()
    if v is not None and not isinstance(v, (str, int, float, bool)):
        return str(v)
    return v


def _snap(obj, fields) -> dict:
    return {f: _plain(getattr(obj, f)) for f in fields}


def tab_mode(s: Scenario) -> str | None:
    """What the card shows: full development tab, version history only (inventory cards), or nothing."""
    if s.origin == "inventory":
        return "versions"
    return "full" if s.lifecycle_stage in SHOW_STAGES else None


def _need(cu: CurrentUser, perm: str) -> None:
    if not cu.has(perm):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")


def _cr(db: Session, s: Scenario, cr_id):
    """2.0.0-b4: the change request a development record belongs to (None = initial development)."""
    if not cr_id:
        return None
    from app.services.changes import get_cr
    return get_cr(db, s, cr_id)


def _live(db: Session, s: Scenario, stages=DEV_STAGES, cr=None, kind: str = "plan") -> str:
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    if cr is not None:  # change-request records: allowed on in-service AND inventory cards; stage never changes
        from app.services.changes import ensure_linkable
        _lock(db, s)
        ensure_linkable(db, s, cr, kind)
        return "change"
    if s.origin != "request":
        raise Conflict("سجل التطوير متاح لطلبات التصميم فقط. السيناريو القائم يعرض سجل الإصدارات فقط.",
                       code="not_a_request")
    stage = _lock(db, s)
    if stage not in stages:
        raise Conflict("لا يمكن تنفيذ هذا الإجراء في المرحلة الحالية للسيناريو.", code="invalid_stage")
    return stage


def _check_version(current: int, sent: int) -> None:
    if current != sent:
        raise Conflict("تم تعديل هذا السجل من مستخدم آخر. يرجى التحديث وإعادة المحاولة.", code="version_conflict")


def _attachment(db: Session, s: Scenario, att_id) -> Attachment | None:
    if not att_id:
        return None
    a = db.get(Attachment, att_id)
    if a is None or a.scenario_id != s.id or a.archived_at is not None:
        raise _invalid("المرفق المختار غير موجود في مرفقات هذا السيناريو.", "invalid_attachment")
    return a


def _advance(db: Session, s: Scenario, current: str, target: str, action: str, cu: CurrentUser, ip,
             reason: str | None = None, extra: dict | None = None) -> str:
    _set_stage(db, s, target, cu)
    record_history(db, s, current, target, action, cu.id, reason)
    audit.record(db, f"stage_{action}", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=_label(s), changes={"lifecycle_stage": {"from": current, "to": target},
                                                   **({"reason": reason} if reason else {}), **(extra or {})})
    return target


def _dev_start(db, s, stage, cu, ip, why: str) -> str:
    if stage == "approved_for_execution":
        return _advance(db, s, stage, "in_development", "dev_start", cu, ip, why)
    return stage


# ------------------------------------------------------------------ meetings
def _meeting(db: Session, s: Scenario, mid) -> ScenarioMeeting:
    m = db.get(ScenarioMeeting, mid)
    if m is None or m.scenario_id != s.id or m.archived_at is not None:
        raise NotFound("الاجتماع غير موجود.")
    return m


def _meeting_perm(cu: CurrentUser, *types: str) -> None:
    for t in types:
        _need(cu, "acceptance.record" if t == "acceptance_test" else "development.manage")


def _replaced_ids(db: Session, s: Scenario) -> set:
    return set(db.scalars(select(ScenarioMeeting.replaces_id).where(
        ScenarioMeeting.scenario_id == s.id, ScenarioMeeting.archived_at.is_(None),
        ScenarioMeeting.replaces_id.is_not(None))))


def create_meeting(db: Session, s: Scenario, data, cu: CurrentUser, ip, cr_id=None) -> ScenarioMeeting:
    _meeting_perm(cu, data.meeting_type)
    cr = _cr(db, s, cr_id)
    stage = _live(db, s, MEETING_STAGES, cr, "meeting:" + data.meeting_type)
    vals = data.model_dump()
    _attachment(db, s, vals["minutes_att_id"])
    if vals["replaces_id"]:
        orig = _meeting(db, s, vals["replaces_id"])
        if orig.status != "closed":
            raise Conflict("الاجتماع المفتوح يعدل مباشرة؛ التصحيح بسجل بديل للاجتماعات المغلقة فقط.",
                           code="replace_open")
        if orig.meeting_type != vals["meeting_type"]:
            raise _invalid("السجل البديل يجب أن يكون من نوع الاجتماع الأصلي نفسه.")
        if orig.change_req_id != (cr.id if cr else None):
            raise _invalid("السجل البديل يجب أن يتبع طلب التعديل نفسه.")
        if orig.id in _replaced_ids(db, s):
            raise Conflict("لهذا الاجتماع سجل بديل مسبقا.", code="already_replaced")
    m = ScenarioMeeting(scenario_id=s.id, status="open", created_by=cu.id, updated_by=cu.id,
                        change_req_id=cr.id if cr else None, **vals)
    db.add(m)
    db.flush()
    audit.record(db, "meeting_create", user=cu.user, ip=ip, entity_type="scenario_meeting", entity_id=m.id,
                 entity_label=_label(s), changes={k: v for k, v in _snap(m, MEETING_FIELDS + (
                     "replaces_id", "change_req_id")).items() if v is not None})
    if m.meeting_type == "developers":
        _dev_start(db, s, stage, cu, ip, "اجتماع المطورين")
    elif m.meeting_type == "acceptance_test" and stage in ("approved_for_execution", "in_development"):
        _advance(db, s, stage, "acceptance", "acceptance", cu, ip, "تسجيل اجتماع اختبار القبول")
    db.commit()
    return m


def update_meeting(db: Session, s: Scenario, mid, data, cu: CurrentUser, ip) -> None:
    m = _meeting(db, s, mid)
    _meeting_perm(cu, m.meeting_type, data.meeting_type)
    _live(db, s, MEETING_STAGES, _cr(db, s, m.change_req_id), "meeting:" + data.meeting_type)
    if m.status != "open":
        raise Conflict("الاجتماع مغلق ولا يعدل. سجل اجتماعا بديلا يشير إليه للتصحيح.", code="meeting_closed")
    _check_version(m.version, data.version)
    vals = data.model_dump(exclude={"version", "replaces_id"})
    _attachment(db, s, vals["minutes_att_id"])
    before = _snap(m, MEETING_FIELDS)
    for k, v in vals.items():
        setattr(m, k, v)
    m.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, _snap(m, MEETING_FIELDS))
    if changes:
        audit.record(db, "meeting_update", user=cu.user, ip=ip, entity_type="scenario_meeting", entity_id=m.id,
                     entity_label=_label(s), changes=changes)
    db.commit()


def reopen_meeting(db: Session, s: Scenario, mid, version: int, cu: CurrentUser, ip) -> None:
    """2.1.0: reopen a closed meeting to correct it (logged). Not while an approved SRS rests on it."""
    m = _meeting(db, s, mid)
    _meeting_perm(cu, m.meeting_type)
    _live(db, s, MEETING_STAGES, _cr(db, s, m.change_req_id), "meeting:" + m.meeting_type)
    if m.status != "closed":
        raise Conflict("الاجتماع مفتوح أصلا.", code="meeting_open")
    _check_version(m.version, version)
    from app.models.srs import SrsDocument
    if db.scalar(select(SrsDocument.id).where(SrsDocument.approval_mtg_id == m.id, SrsDocument.status == "approved")):
        raise Conflict("اعتمدت وثيقة المتطلبات على هذا الاجتماع. ألغ اعتمادها أولا.", code="meeting_in_use")
    m.status, m.closed_by, m.closed_at, m.updated_by = "open", None, None, cu.id
    audit.record(db, "meeting_reopen", user=cu.user, ip=ip, entity_type="scenario_meeting", entity_id=m.id,
                 entity_label=_label(s), changes={"meeting_type": m.meeting_type})
    db.commit()


def close_meeting(db: Session, s: Scenario, mid, data, cu: CurrentUser, ip) -> None:
    m = _meeting(db, s, mid)
    _meeting_perm(cu, m.meeting_type)
    stage = _live(db, s, MEETING_STAGES, _cr(db, s, m.change_req_id), "meeting:" + m.meeting_type)
    if m.status != "open":
        raise Conflict("الاجتماع مغلق مسبقا.", code="meeting_closed")
    _check_version(m.version, data.version)
    att_id = data.minutes_att_id or m.minutes_att_id
    att = _attachment(db, s, att_id)
    # 2.1.0 (personal use): signed minutes are recommended, no longer required to close a meeting
    if m.meeting_type == "acceptance_test":
        if not data.result:
            raise _invalid("حدد نتيجة اختبار القبول.", "result_required")
        m.result = data.result
    elif data.result:
        raise _invalid("النتيجة تسجل لاجتماع اختبار القبول فقط.")
    m.minutes_att_id = att.id if att else None
    m.minutes_sha256 = att.sha256 if att else None
    m.status, m.closed_by, m.closed_at, m.updated_by = "closed", cu.id, utcnow(), cu.id
    db.flush()
    audit.record(db, "meeting_close", user=cu.user, ip=ip, entity_type="scenario_meeting", entity_id=m.id,
                 entity_label=_label(s), changes={"meeting_type": m.meeting_type, "result": m.result,
                                                  "minutes": att.original_name if att else None,
                                                  "minutes_sha256": m.minutes_sha256})
    if m.meeting_type == "acceptance_test":
        if m.result == "rejected" and stage == "acceptance":
            _advance(db, s, stage, "in_development", "accept_fail", cu, ip, "نتيجة اختبار القبول: غير معتمد")
        elif m.result in ACCEPTED and stage in ("approved_for_execution", "in_development"):
            _advance(db, s, stage, "acceptance", "acceptance", cu, ip, "اعتماد اختبار القبول")
        from app.services.pipeline import notify_acceptance_result
        notify_acceptance_result(db, s, m, cu)
    elif m.meeting_type == "requirements_approval":
        from app.services.reminders import on_requirements_meeting_closed
        on_requirements_meeting_closed(db, s, m, cu)
    db.commit()


def archive_meeting(db: Session, s: Scenario, mid, version: int, cu: CurrentUser, ip) -> None:
    m = _meeting(db, s, mid)
    _meeting_perm(cu, m.meeting_type)
    _live(db, s, MEETING_STAGES, _cr(db, s, m.change_req_id), "meeting:" + m.meeting_type)
    if m.status != "open":
        raise Conflict("الاجتماع المغلق لا يحذف. سجل اجتماعا بديلا يشير إليه للتصحيح.", code="meeting_closed")
    _check_version(m.version, version)
    m.archived_at, m.archived_by, m.updated_by = utcnow(), cu.id, cu.id
    audit.record(db, "meeting_archive", user=cu.user, ip=ip, entity_type="scenario_meeting", entity_id=m.id,
                 entity_label=_label(s), changes={"meeting_type": m.meeting_type})
    db.commit()


def _ctx(col, cr_id):
    return col == cr_id if cr_id else col.is_(None)


def accepted_meeting(db: Session, s: Scenario, cr_id=None) -> ScenarioMeeting | None:
    """Latest closed acceptance-test meeting with an accepting result that no replacement record supersedes."""
    replaced = _replaced_ids(db, s)
    rows = db.scalars(select(ScenarioMeeting).where(
        ScenarioMeeting.scenario_id == s.id, ScenarioMeeting.archived_at.is_(None),
        _ctx(ScenarioMeeting.change_req_id, cr_id), ScenarioMeeting.meeting_type == "acceptance_test",
        ScenarioMeeting.status == "closed").order_by(ScenarioMeeting.closed_at.desc()))
    for m in rows:
        if m.id not in replaced:
            return m if m.result in ACCEPTED else None
    return None


# ------------------------------------------------------------------ plan and phases
def get_plan(db: Session, s: Scenario, cr_id=None) -> ScenarioPlan | None:
    return db.scalar(select(ScenarioPlan).where(ScenarioPlan.scenario_id == s.id, _ctx(ScenarioPlan.change_req_id, cr_id),
                                                ScenarioPlan.archived_at.is_(None)))


def _ensure_plan(db: Session, s: Scenario, cu: CurrentUser, ip, stage: str, cr=None) -> ScenarioPlan:
    p = get_plan(db, s, cr.id if cr else None)
    if p is None:
        p = ScenarioPlan(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, change_req_id=cr.id if cr else None)
        db.add(p)
        db.flush()
        audit.record(db, "plan_create", user=cu.user, ip=ip, entity_type="scenario_plan", entity_id=p.id,
                     entity_label=_label(s), changes={"change_req_id": str(cr.id)} if cr else None)
        _dev_start(db, s, stage, cu, ip, "حفظ خطة المشروع")
    if cr is not None:
        from app.services.changes import start_if_approved
        start_if_approved(db, s, cr, cu, ip, "بدء تنفيذ خطة التعديل")
    return p


def save_plan(db: Session, s: Scenario, data, cu: CurrentUser, ip, cr_id=None) -> None:
    _need(cu, "development.manage")
    cr = _cr(db, s, cr_id)
    stage = _live(db, s, DEV_STAGES, cr)
    p = get_plan(db, s, cr_id)
    _check_version(p.version if p else 0, data.version)
    p = p or _ensure_plan(db, s, cu, ip, stage, cr)
    before = _snap(p, ("methodology", "notes"))
    p.methodology, p.notes, p.updated_by = data.methodology, data.notes, cu.id
    db.flush()
    changes = audit.diff(before, _snap(p, ("methodology", "notes")))
    if changes:
        audit.record(db, "plan_update", user=cu.user, ip=ip, entity_type="scenario_plan", entity_id=p.id,
                     entity_label=_label(s), changes=changes)
    db.commit()


def _phase(db: Session, s: Scenario, pid) -> ScenarioPlanPhase:
    ph = db.get(ScenarioPlanPhase, pid)
    p = db.get(ScenarioPlan, ph.plan_id) if ph else None
    if ph is None or ph.archived_at is not None or p is None or p.scenario_id != s.id:
        raise NotFound("المرحلة غير موجودة.")
    return ph


def _phase_live(db: Session, s: Scenario, pid, stages=DEV_STAGES, kind="plan") -> ScenarioPlanPhase:
    ph = _phase(db, s, pid)
    plan = db.get(ScenarioPlan, ph.plan_id)
    _live(db, s, stages, _cr(db, s, plan.change_req_id), kind)
    return ph


def _phase_values(db: Session, s: Scenario, data) -> dict:
    vals = data.model_dump(exclude={"version", "sort_order"})
    for a, b in (("planned_start", "planned_end"), ("actual_start", "actual_end")):
        if vals[a] and vals[b] and vals[b] < vals[a]:
            raise _invalid("تاريخ النهاية يجب أن يكون بعد تاريخ البداية.", "invalid_dates")
    if vals["responsible_id"]:
        u = db.get(User, vals["responsible_id"])
        if u is None or u.archived_at is not None or not u.is_active:
            raise _invalid("المسؤول المختار غير موجود أو غير نشط.")
    _attachment(db, s, vals["attachment_id"])
    return vals


def _notify_responsible(db: Session, s: Scenario, ph: ScenarioPlanPhase, cu: CurrentUser) -> None:
    """2.1.0: the person put in charge of a development phase gets an in-app alert (not when it is yourself)."""
    if ph.responsible_id and ph.responsible_id != cu.id:
        due = f" – التسليم المخطط {ph.planned_end.isoformat()}" if ph.planned_end else ""
        notify(db, ph.responsible_id, "phase_assigned", "كُلّفت بمرحلة تطوير: " + s.name_ar[:150],
               f"{s.reference_no} – {ph.name}{due}", link=f"#/scenario?id={s.id}&tab=development",
               entity_type="plan_phase", entity_id=ph.id)


def add_phase(db: Session, s: Scenario, data, cu: CurrentUser, ip, cr_id=None) -> ScenarioPlanPhase:
    _need(cu, "development.manage")
    cr = _cr(db, s, cr_id)
    stage = _live(db, s, DEV_STAGES, cr)
    vals = _phase_values(db, s, data)
    p = _ensure_plan(db, s, cu, ip, stage, cr)
    order = data.sort_order
    if order is None:
        order = (db.scalar(select(func.max(ScenarioPlanPhase.sort_order)).where(
            ScenarioPlanPhase.plan_id == p.id, ScenarioPlanPhase.archived_at.is_(None))) or 0) + 1
    ph = ScenarioPlanPhase(plan_id=p.id, sort_order=order, created_by=cu.id, updated_by=cu.id, **vals)
    db.add(ph)
    db.flush()
    audit.record(db, "phase_create", user=cu.user, ip=ip, entity_type="plan_phase", entity_id=ph.id,
                 entity_label=_label(s), changes={k: v for k, v in _snap(ph, PHASE_FIELDS).items() if v is not None})
    _notify_responsible(db, s, ph, cu)
    db.commit()
    return ph


def update_phase(db: Session, s: Scenario, pid, data, cu: CurrentUser, ip) -> None:
    _need(cu, "development.manage")
    ph = _phase_live(db, s, pid)
    _check_version(ph.version, data.version)
    vals = _phase_values(db, s, data)
    before = _snap(ph, PHASE_FIELDS + ("sort_order",))
    old_responsible = ph.responsible_id
    for k, v in vals.items():
        setattr(ph, k, v)
    if data.sort_order is not None:
        ph.sort_order = data.sort_order
    ph.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, _snap(ph, PHASE_FIELDS + ("sort_order",)))
    if changes:
        audit.record(db, "phase_update", user=cu.user, ip=ip, entity_type="plan_phase", entity_id=ph.id,
                     entity_label=_label(s), changes=changes)
    if ph.responsible_id != old_responsible:
        _notify_responsible(db, s, ph, cu)
    db.commit()


def archive_phase(db: Session, s: Scenario, pid, version: int, cu: CurrentUser, ip) -> None:
    _need(cu, "development.manage")
    ph = _phase_live(db, s, pid)
    _check_version(ph.version, version)
    if ph.test_result:
        raise Conflict("لا تحذف مرحلة سجلت نتيجة اختبارها.", code="phase_tested")
    ph.archived_at, ph.archived_by, ph.updated_by = utcnow(), cu.id, cu.id
    audit.record(db, "phase_archive", user=cu.user, ip=ip, entity_type="plan_phase", entity_id=ph.id,
                 entity_label=_label(s), changes={"name": ph.name})
    db.commit()


def test_phase(db: Session, s: Scenario, pid, data, cu: CurrentUser, ip) -> None:
    _need(cu, "phases.test")
    ph = _phase_live(db, s, pid, ("in_development", "acceptance"), "test")
    _check_version(ph.version, data.version)
    att = _attachment(db, s, data.attachment_id)
    from app.services.workflow import today_local
    fields = ("test_result", "test_date", "entity_joined", "test_notes", "tested_by", "attachment_id")
    before = _snap(ph, fields)
    ph.test_result, ph.test_date = data.test_result, data.test_date or today_local()
    ph.entity_joined, ph.test_notes = data.entity_joined, data.test_notes
    if att is not None:
        ph.attachment_id = att.id
    ph.tested_by, ph.tested_at, ph.updated_by = cu.id, utcnow(), cu.id
    db.flush()
    audit.record(db, "phase_test", user=cu.user, ip=ip, entity_type="plan_phase", entity_id=ph.id,
                 entity_label=_label(s), changes={"phase": ph.name, **audit.diff(before, _snap(ph, fields))})
    from app.services.reminders import on_phase_test
    on_phase_test(db, s, ph, cu)
    db.commit()


def clear_phase_test(db: Session, s: Scenario, pid, version: int, cu: CurrentUser, ip) -> None:
    """2.1.0: undo a phase test result (logged)."""
    _need(cu, "phases.test")
    ph = _phase_live(db, s, pid, ("in_development", "acceptance"), "test")
    _check_version(ph.version, version)
    if not ph.test_result:
        raise Conflict("لا توجد نتيجة اختبار لهذه المرحلة.", code="no_test")
    before = {"test_result": ph.test_result, "test_date": str(ph.test_date or "")}
    ph.test_result = ph.test_date = ph.test_notes = ph.tested_by = ph.tested_at = None
    ph.entity_joined = None
    ph.updated_by = cu.id
    audit.record(db, "phase_test_clear", user=cu.user, ip=ip, entity_type="plan_phase", entity_id=ph.id,
                 entity_label=_label(s), changes={"phase": ph.name, **before})
    db.commit()


# ------------------------------------------------------------------ handover
def get_handover(db: Session, s: Scenario) -> ScenarioHandover | None:
    return db.scalar(select(ScenarioHandover).where(
        ScenarioHandover.scenario_id == s.id, ScenarioHandover.change_req_id.is_(None),
        ScenarioHandover.archived_at.is_(None)))


def handover(db: Session, s: Scenario, data, cu: CurrentUser, ip) -> ScenarioHandover:
    _need(cu, "development.manage")
    stage = _live(db, s, ("in_development", "acceptance"))
    if get_handover(db, s) is not None:
        raise Conflict("سجل تسليم السيناريو موجود مسبقا.", code="already_handed_over")
    dept = db.get(Department, data.receiving_dept_id)
    if dept is None or dept.archived_at is not None or not dept.is_active:
        raise _invalid("القسم المستلم غير موجود أو غير نشط.")
    label = data.version_label.strip()
    if db.scalar(select(ScenarioVersion.id).where(ScenarioVersion.scenario_id == s.id,
                                                  ScenarioVersion.version_label == label)):
        raise Conflict("رقم الإصدار مسجل مسبقا لهذا السيناريو.", code="version_exists")
    att = _attachment(db, s, data.minutes_att_id)
    acc = accepted_meeting(db, s)
    override = None
    if acc is None:
        # 2.1.0: acceptance test is optional; the skip is recorded (with the owner's note when given)
        if not cu.has("requests.approve"):
            raise Forbidden("التسليم دون اختبار قبول يتطلب صلاحية اعتماد الطلبات.", code="override_forbidden")
        override = (data.override_reason or "").strip() or "تسليم دون اختبار قبول"
    from app.services.srs import approved_doc
    srs_doc = approved_doc(db, s)  # 2.0.0-b3: warn (never block) when no approved SRS exists
    vals = data.model_dump(exclude={"override_reason", "version_label"})
    h = ScenarioHandover(scenario_id=s.id, version_label=label, override_reason=override,
                         acceptance_mtg_id=acc.id if acc else None, created_by=cu.id, updated_by=cu.id, **vals)
    db.add(h)
    db.flush()
    db.add(ScenarioVersion(scenario_id=s.id, version_label=label, released_on=h.handover_date, source="handover",
                           handover_id=h.id, summary="الإصدار الأول عند التسليم", created_by=cu.id, updated_by=cu.id))

    # Fill the card automatically (only empty dates; operational status becomes "active").
    filled: dict = {}
    phases = list(db.scalars(select(ScenarioPlanPhase).join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
                             .where(ScenarioPlan.scenario_id == s.id, ScenarioPlan.change_req_id.is_(None),
                                    ScenarioPlan.archived_at.is_(None), ScenarioPlanPhase.archived_at.is_(None))))
    starts = [d for p in phases for d in (p.actual_start or p.planned_start,) if d]
    ends = [d for p in phases for d in (p.actual_end,) if d]
    auto = {"first_run_date": h.handover_date, "dev_start_date": min(starts) if starts else None,
            "dev_end_date": max(ends) if ends else h.handover_date}
    for k, v in auto.items():
        if v and getattr(s, k) is None:
            filled[k] = {"from": None, "to": v.isoformat()}
            setattr(s, k, v)
    active = db.scalar(select(ReferenceData.id).where(ReferenceData.category == "operational_status",
                                                      ReferenceData.code == "active"))
    if active and s.operational_status_id != active:
        filled["operational_status_id"] = {"from": str(s.operational_status_id) if s.operational_status_id else None,
                                           "to": str(active)}
        s.operational_status_id = active
    s.updated_by = cu.id
    tech = db.get(ScenarioTechnical, s.id)
    if tech is None:
        tech = ScenarioTechnical(scenario_id=s.id, created_by=cu.id)
        db.add(tech)
    if tech.scenario_version != label:
        filled["scenario_version"] = {"from": tech.scenario_version, "to": label}
    tech.scenario_version, tech.last_update_date, tech.updated_by = label, h.handover_date, cu.id
    db.flush()
    audit.record(db, "handover", user=cu.user, ip=ip, entity_type="scenario_handover", entity_id=h.id,
                 entity_label=_label(s), changes={
                     "receiving_dept": dept.name_ar, "receiver_name": h.receiver_name,
                     "handover_date": h.handover_date.isoformat(), "version_label": label,
                     "acceptance_meeting": str(acc.id) if acc else None,
                     **({"override_reason": override} if override else {}),
                     **({"minutes": att.original_name, "minutes_sha256": att.sha256} if att else {}),
                     "srs_approved_version": srs_doc.version_no if srs_doc else None,
                     "auto_filled": filled})
    _advance(db, s, stage, "in_service", "handover", cu, ip,
             f"تجاوز شرط القبول: {override}" if override else "تسليم السيناريو للقسم المستلم",
             {"override": bool(override)})
    from app.services.reminders import on_handover
    on_handover(db, s, h, cu)
    db.commit()
    return h


# ------------------------------------------------------------------ attachments protection
def attachment_locked(db: Session, attachment_id) -> bool:
    """True when the file is evidence of a closed meeting, a tested phase or a handover (not archivable)."""
    q1 = select(ScenarioMeeting.id).where(ScenarioMeeting.minutes_att_id == attachment_id,
                                          ScenarioMeeting.status == "closed", ScenarioMeeting.archived_at.is_(None))
    q2 = select(ScenarioPlanPhase.id).where(ScenarioPlanPhase.attachment_id == attachment_id,
                                            ScenarioPlanPhase.test_result.is_not(None),
                                            ScenarioPlanPhase.archived_at.is_(None))
    q3 = select(ScenarioHandover.id).where(ScenarioHandover.minutes_att_id == attachment_id,
                                           ScenarioHandover.archived_at.is_(None))
    from app.models.evaluation import ImprovementOpportunity
    q4 = select(ImprovementOpportunity.id).where(ImprovementOpportunity.attachment_id == attachment_id,
                                                 ImprovementOpportunity.status == "completed",
                                                 ImprovementOpportunity.archived_at.is_(None))
    return any(db.scalar(q.limit(1)) for q in (q1, q2, q3, q4))


def can_upload_for_development(cu: CurrentUser, s: Scenario) -> bool:
    if s.archived_at is not None or not cu.has("documents.upload"):
        return False
    if s.origin == "request" and any(cu.has(p) for p in DEV_PERMS) and s.lifecycle_stage in MEETING_STAGES:
        return True
    # 2.0.0-b4: change-request evidence (request attachments, minutes, phase tests) on in-service / inventory cards
    from app.services.changes import allowed_on
    return allowed_on(s) and any(cu.has(p) for p in DEV_PERMS + ("changes.manage",))


# ------------------------------------------------------------------ read model
def _names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}


def versions(db: Session, s: Scenario) -> list[dict]:
    rows = db.scalars(select(ScenarioVersion).where(ScenarioVersion.scenario_id == s.id,
                                                    ScenarioVersion.archived_at.is_(None))
                      .order_by(ScenarioVersion.released_on.desc().nullslast(), ScenarioVersion.created_at.desc()))
    return [{"id": str(v.id), "version_label": v.version_label, "released_on": _plain(v.released_on),
             "summary": v.summary, "source": v.source, "change_req_id": _plain(v.change_req_id),
             "handover_id": _plain(v.handover_id)} for v in rows]


def payload(db: Session, s: Scenario, cu: CurrentUser, cr_id=None) -> dict:
    cr = _cr(db, s, cr_id)
    mode = "change" if cr else tab_mode(s)
    out: dict = {"mode": mode, "stage": s.lifecycle_stage, "origin": s.origin, "versions": versions(db, s)}
    if mode not in ("full", "change"):
        return out
    live = s.archived_at is None
    stage = s.lifecycle_stage
    meetings = list(db.scalars(select(ScenarioMeeting).where(
        ScenarioMeeting.scenario_id == s.id, ScenarioMeeting.archived_at.is_(None),
        _ctx(ScenarioMeeting.change_req_id, cr_id))
        .order_by(ScenarioMeeting.meeting_date.desc(), ScenarioMeeting.created_at.desc())))
    plan = get_plan(db, s, cr_id)
    phases = list(db.scalars(select(ScenarioPlanPhase).where(
        ScenarioPlanPhase.plan_id == plan.id, ScenarioPlanPhase.archived_at.is_(None))
        .order_by(ScenarioPlanPhase.sort_order, ScenarioPlanPhase.created_at))) if plan else []
    h = get_handover(db, s) if cr is None else None
    att_ids = {m.minutes_att_id for m in meetings} | {p.attachment_id for p in phases} | \
        ({h.minutes_att_id} if h else set())
    att_ids.discard(None)
    attachments, selectable = {}, []
    if cu.has("documents.view"):
        for a in db.scalars(select(Attachment).where(
                Attachment.scenario_id == s.id, or_(Attachment.archived_at.is_(None), Attachment.id.in_(att_ids)))
                .order_by(Attachment.created_at.desc())):
            attachments[a.id] = a.original_name
            if a.archived_at is None:
                selectable.append({"id": str(a.id), "name": a.original_name})
    names = _names(db, {m.closed_by for m in meetings} | {m.created_by for m in meetings} |
                   {p.responsible_id for p in phases} | {p.tested_by for p in phases} | ({h.created_by} if h else set()))
    replaced_by = {m.replaces_id: str(m.id) for m in meetings if m.replaces_id}
    acc = accepted_meeting(db, s, cr_id)

    def m_out(m: ScenarioMeeting) -> dict:
        return {"id": str(m.id), "version": m.version, "meeting_type": m.meeting_type,
                "meeting_date": _plain(m.meeting_date), "subject": m.subject, "attendees": m.attendees,
                "entity_rep_name": m.entity_rep_name, "entity_rep_role": m.entity_rep_role,
                "decisions": m.decisions, "result": m.result, "status": m.status,
                "closed_by_name": names.get(m.closed_by), "closed_at": _plain(m.closed_at),
                "created_by_name": names.get(m.created_by),
                "minutes_att_id": _plain(m.minutes_att_id), "minutes_name": attachments.get(m.minutes_att_id),
                "minutes_sha256": m.minutes_sha256, "replaces_id": _plain(m.replaces_id),
                "replaced_by": replaced_by.get(m.id)}

    from app.services.workflow import today_local
    today = today_local()

    def p_out(p: ScenarioPlanPhase) -> dict:
        late = bool(p.planned_end and not p.actual_end and p.planned_end < today)
        return {"id": str(p.id), "version": p.version, "sort_order": p.sort_order, "name": p.name,
                "deliverable": p.deliverable, **{k: _plain(getattr(p, k)) for k in (
                    "planned_start", "planned_end", "actual_start", "actual_end", "test_date", "tested_at")},
                "responsible_id": _plain(p.responsible_id), "responsible_name": names.get(p.responsible_id),
                "notes": p.notes, "test_result": p.test_result, "tested_by_name": names.get(p.tested_by),
                "entity_joined": p.entity_joined, "test_notes": p.test_notes,
                "attachment_id": _plain(p.attachment_id), "attachment_name": attachments.get(p.attachment_id),
                "late": late, "can_test": live and (f["test"] if cr else stage in ("in_development", "acceptance"))
                and cu.has("phases.test")}

    from app.services.changes import flags
    f = flags(cr)

    dev_open = live and stage in DEV_STAGES
    if cr is not None:
        can = {"manage": live and f["plan"] and cu.has("development.manage"),
               "meetings": live and f["meetings"] and cu.has("development.manage"),
               "acceptance": live and f["acceptance"] and cu.has("acceptance.record"),
               "test": live and f["test"] and cu.has("phases.test"), "handover": False, "override_handover": False,
               "upload": can_upload_for_development(cu, s), "req_approval": f["req_approval"],
               "acceptance_meeting": f["acceptance"]}
    else:
        can = None
    can = can or {
        "manage": dev_open and cu.has("development.manage"),
        "meetings": live and stage in MEETING_STAGES and cu.has("development.manage"),
        "acceptance": live and stage in MEETING_STAGES and cu.has("acceptance.record"),
        "test": live and stage in ("in_development", "acceptance") and cu.has("phases.test"),
        "handover": live and stage in ("in_development", "acceptance") and h is None and cu.has("development.manage"),
        "override_handover": cu.has("requests.approve"),
        "upload": can_upload_for_development(cu, s), "req_approval": True, "acceptance_meeting": True,
    }
    out.update({"change_req_id": str(cr.id) if cr else None,
        "can": can,
        "meetings": [m_out(m) for m in meetings],
        "plan": ({"id": str(plan.id), "version": plan.version, "methodology": plan.methodology, "notes": plan.notes}
                 if plan else {"version": 0, "methodology": None, "notes": None}),
        "phases": [p_out(p) for p in phases],
        "handover": ({**{k: _plain(getattr(h, k)) for k in (
            "id", "handover_date", "receiving_dept_id", "receiver_name", "item_package", "item_op_guide",
            "item_trainer_guide", "item_source_files", "item_other", "notes", "version_label", "minutes_att_id",
            "acceptance_mtg_id", "override_reason", "created_at")},
            "receiving_dept": (db.get(Department, h.receiving_dept_id).name_ar),
            "minutes_name": attachments.get(h.minutes_att_id), "created_by_name": names.get(h.created_by)}
            if h else None),
        "acceptance_ok": acc is not None,
        "srs_approved": _srs_approved(db, s),
        "attachments": selectable,
        "users": ([{"id": str(u.id), "full_name": u.full_name} for u in sorted(
            _dev_users(db), key=lambda u: u.full_name)] if can["manage"] else []),
    })
    return out


def _srs_approved(db: Session, s: Scenario) -> bool:
    from app.services.srs import approved_doc
    return approved_doc(db, s) is not None


def _dev_users(db: Session) -> list[User]:
    from app.services.workflow import users_with
    return users_with(db, "scenarios.view_all", "scenarios.view_assigned")
