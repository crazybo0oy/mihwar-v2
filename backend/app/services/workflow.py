"""Assignments, data-collection workflow, review comments, field flags, verification, due-date notifications."""
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.services.counters import lock_counter
from app.models.base import utcnow
from app.models.identity import Permission, Role, RolePermission, User, UserRole
from app.models.scenario import ReferenceCounter, Scenario
from app.models.workflow import (
    Approval, Assignment, AssignmentSection, ReviewComment, ScenarioFieldFlag, SectionVerification, WorkflowHistory,
)
from app.security.deps import CurrentUser
from app.services import access, audit, completeness
from app.services.notifications import notify

STATUS_AR = {"not_started": "لم يبدأ", "in_progress": "قيد الإدخال", "pending_review": "بانتظار المراجعة",
             "returned": "معاد للتعديل", "approved": "معتمد"}
EDIT_SECTIONS = set(access.SECTION_PERMS)
SECTION_REQUIRES = {**{s: access.SECTION_PERMS[s] for s in EDIT_SECTIONS},
                    "attachments": ("documents.upload",), "review": ("workflow.review",)}


def today_local() -> date:
    return datetime.now(ZoneInfo(get_settings().display_timezone)).date()


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def _link(s: Scenario, tab: str | None = None) -> str:
    return f"#/scenario?id={s.id}" + (f"&tab={tab}" if tab else "")


# ------------------------------------------------------------------ users by permission
def user_permissions(db: Session, user_id) -> set[str]:
    rows = db.scalars(select(Permission.code).join(RolePermission, RolePermission.permission_id == Permission.id)
                      .join(Role, Role.id == RolePermission.role_id).join(UserRole, UserRole.role_id == Role.id)
                      .where(UserRole.user_id == user_id, Role.archived_at.is_(None)))
    return set(rows)


def users_with(db: Session, *codes: str) -> list[User]:
    q = (select(User).join(UserRole, UserRole.user_id == User.id).join(Role, Role.id == UserRole.role_id)
         .join(RolePermission, RolePermission.role_id == Role.id)
         .join(Permission, Permission.id == RolePermission.permission_id)
         .where(Permission.code.in_(codes), Role.archived_at.is_(None), User.is_active.is_(True),
                User.archived_at.is_(None)).distinct())
    return list(db.scalars(q))


# ------------------------------------------------------------------ assignment numbers
def next_assignment_no(db: Session) -> str:
    year = today_local().year
    key = f"assignment:{year}"
    c = lock_counter(db, key)
    c.last_value += 1
    db.flush()
    return f"ASG-{year}-{c.last_value:04d}"


# ------------------------------------------------------------------ assignments
def _sections_of(db: Session, assignment_id) -> list[str]:
    order = list(completeness.SECTION_LABELS)
    codes = db.scalars(select(AssignmentSection.section_code).where(AssignmentSection.assignment_id == assignment_id))
    return sorted(codes, key=order.index)


def _check_assignee(db: Session, assignee: User | None, sections: list[str]) -> None:
    if assignee is None or not assignee.is_active or assignee.archived_at is not None:
        raise AppError("الموظف المختار غير موجود أو غير فعال.", code="invalid_assignee", status_code=422)
    perms = user_permissions(db, assignee.id)
    if not perms & {"scenarios.view_all", "scenarios.view_assigned"}:
        raise AppError("لا يملك الموظف صلاحية الاطلاع على السيناريوهات.", code="assignee_no_access", status_code=422)
    lacking = [completeness.SECTION_LABELS[s] for s in sections if not perms & set(SECTION_REQUIRES[s])]
    if lacking:
        raise AppError("لا يملك الموظف الصلاحية اللازمة للأقسام: " + "، ".join(lacking), code="assignee_lacks_permission",
                       status_code=422)


def create_assignment(db: Session, data, cu: CurrentUser, ip: str | None) -> Assignment:
    s = db.get(Scenario, data.scenario_id)
    access.ensure_view(cu, s)
    if s.archived_at is not None:
        raise AppError("لا يمكن التكليف على سيناريو مؤرشف.", code="scenario_archived", status_code=422)
    if s.data_status == "approved":
        raise AppError("البطاقة معتمدة. أعد فتحها قبل توزيع تكليفات جديدة.", code="scenario_approved", status_code=422)
    assignee = db.get(User, data.assignee_id)
    _check_assignee(db, assignee, data.sections)
    a = Assignment(assignment_no=next_assignment_no(db), scenario_id=s.id, assignee_id=assignee.id,
                   description=data.description, assigned_on=today_local(), due_date=data.due_date,
                   priority=data.priority, status="new", created_by=cu.id, updated_by=cu.id, is_demo=s.is_demo)
    db.add(a)
    db.flush()
    for sec in data.sections:
        db.add(AssignmentSection(assignment_id=a.id, section_code=sec))
    labels = "، ".join(completeness.SECTION_LABELS[x] for x in data.sections)
    notify(db, assignee.id, "assignment_new", "تكليف جديد: " + s.name_ar[:150],
           f"{a.assignment_no} – الأقسام: {labels}" + (f" – الموعد المستهدف {a.due_date.isoformat()}" if a.due_date else ""),
           link=_link(s), entity_type="assignment", entity_id=a.id)
    audit.record(db, "assignment", user=cu.user, ip=ip, entity_type="assignment", entity_id=a.id,
                 entity_label=f"{a.assignment_no} – {s.reference_no}",
                 changes={"assignee": assignee.username, "sections": data.sections, "due_date": str(a.due_date or "")})
    db.commit()
    return a


def update_assignment(db: Session, a: Assignment, data, cu: CurrentUser, ip: str | None) -> Assignment:
    if a.version != data.version:
        raise Conflict("تم تعديل التكليف من مستخدم آخر. يرجى التحديث.", code="version_conflict")
    if a.status in ("completed", "cancelled") and data.status not in ("completed", "cancelled"):
        pass  # reopening an assignment is allowed for the manager
    before = {"description": a.description, "due_date": str(a.due_date or ""), "priority": a.priority,
              "status": a.status, "sections": _sections_of(db, a.id), "reviewer_notes": a.reviewer_notes}
    assignee = db.get(User, a.assignee_id)
    _check_assignee(db, assignee, data.sections)
    a.description, a.due_date, a.priority = data.description, data.due_date, data.priority
    a.reviewer_notes = data.reviewer_notes
    if data.status != a.status:
        a.status = data.status
        a.completed_at = utcnow() if data.status == "completed" else None
    if before["due_date"] != str(a.due_date or ""):
        a.due_soon_sent_at = a.overdue_sent_at = None
    a.updated_by = cu.id
    db.execute(delete(AssignmentSection).where(AssignmentSection.assignment_id == a.id))
    for sec in data.sections:
        db.add(AssignmentSection(assignment_id=a.id, section_code=sec))
    db.flush()
    after = {"description": a.description, "due_date": str(a.due_date or ""), "priority": a.priority,
             "status": a.status, "sections": list(data.sections), "reviewer_notes": a.reviewer_notes}
    changes = audit.diff(before, after)
    if changes:
        audit.record(db, "update", user=cu.user, ip=ip, entity_type="assignment", entity_id=a.id,
                     entity_label=a.assignment_no, changes=changes)
        if a.status == "cancelled" and before["status"] != "cancelled":
            notify(db, a.assignee_id, "assignment_cancelled", f"ألغي التكليف {a.assignment_no}", link="#/assignments",
                   entity_type="assignment", entity_id=a.id)
    db.commit()
    return a


def update_own(db: Session, a: Assignment, data, cu: CurrentUser, ip: str | None) -> Assignment:
    if a.assignee_id != cu.id:
        raise NotFound("التكليف غير موجود.")
    if a.version != data.version:
        raise Conflict("تم تعديل التكليف. يرجى التحديث.", code="version_conflict")
    if a.status in ("completed", "cancelled"):
        raise Forbidden("التكليف مغلق.")
    before = a.employee_notes
    a.employee_notes = data.employee_notes
    if data.start and a.status == "new":
        a.status = "in_progress"
    a.updated_by = cu.id
    audit.record(db, "update", user=cu.user, ip=ip, entity_type="assignment", entity_id=a.id,
                 entity_label=a.assignment_no, changes={"employee_notes": {"from": before, "to": a.employee_notes}})
    db.commit()
    return a


def is_overdue(a: Assignment, today: date) -> bool:
    return bool(a.due_date and a.due_date < today and a.status not in ("completed", "cancelled"))


def assignment_out(db: Session, a: Assignment, s: Scenario, assignee: User | None, assigner: User | None,
                   today: date, with_progress: bool = True) -> dict:
    sections = _sections_of(db, a.id)
    data_sections = [x for x in sections if x in completeness.REQUIRED]
    progress = None
    if a.status == "completed":
        progress = 100
    elif with_progress and data_sections:
        progress = completeness.section_pct(db, s, data_sections)
    return {
        "id": str(a.id), "assignment_no": a.assignment_no, "scenario_id": str(s.id),
        "scenario_reference_no": s.reference_no, "scenario_name": s.name_ar, "scenario_status": s.data_status,
        "assignee_id": str(a.assignee_id), "assignee_name": assignee.full_name if assignee else None,
        "assigned_by_name": assigner.full_name if assigner else None,
        "sections": sections, "description": a.description, "assigned_on": a.assigned_on.isoformat(),
        "due_date": a.due_date.isoformat() if a.due_date else None, "priority": a.priority, "status": a.status,
        "progress": progress, "overdue": is_overdue(a, today),
        "days_left": (a.due_date - today).days if a.due_date else None,
        "employee_notes": a.employee_notes, "reviewer_notes": a.reviewer_notes,
        "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        "is_demo": a.is_demo, "version": a.version,
    }


def list_assignments(db: Session, *, assignee_id=None, scenario_id=None, status=None, view=None, q=None,
                     page=1, page_size=20, sort="due_date"):
    from sqlalchemy.orm import aliased
    Assignee, Assigner = aliased(User), aliased(User)
    today = today_local()
    qy = (select(Assignment, Scenario, Assignee, Assigner).join(Scenario, Scenario.id == Assignment.scenario_id)
          .join(Assignee, Assignee.id == Assignment.assignee_id).outerjoin(Assigner, Assigner.id == Assignment.created_by)
          .where(Assignment.archived_at.is_(None), Scenario.archived_at.is_(None)))
    if assignee_id:
        qy = qy.where(Assignment.assignee_id == assignee_id)
    if scenario_id:
        qy = qy.where(Assignment.scenario_id == scenario_id)
    if status:
        qy = qy.where(Assignment.status == status)
    open_states = ("new", "in_progress", "submitted", "returned")
    if view == "open":
        qy = qy.where(Assignment.status.in_(open_states))
    elif view == "overdue":
        qy = qy.where(Assignment.status.in_(open_states), Assignment.due_date < today)
    elif view == "done":
        qy = qy.where(Assignment.status == "completed")
    if q:
        from app.services.scenarios import normalize
        for term in normalize(q).split()[:6]:
            qy = qy.where(or_(Scenario.search_text.like(f"%{term}%"), func.lower(Assignment.assignment_no).like(f"%{term}%"),
                              func.lower(Assignee.full_name).like(f"%{term}%")))
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    order = {"due_date": (Assignment.due_date.is_(None), Assignment.due_date, Assignment.assignment_no),
             "-created_at": (Assignment.created_at.desc(),),
             "assignment_no": (Assignment.assignment_no,)}[sort]
    rows = db.execute(qy.order_by(*order).offset((page - 1) * page_size).limit(page_size)).all()
    return [assignment_out(db, a, s, u, g, today) for a, s, u, g in rows], total


def team_progress(db: Session) -> list[dict]:
    today = today_local()
    rows = db.execute(select(Assignment.assignee_id, Assignment.status, Assignment.due_date)
                      .join(Scenario, Scenario.id == Assignment.scenario_id)
                      .where(Assignment.archived_at.is_(None), Scenario.archived_at.is_(None),
                             Assignment.status != "cancelled")).all()
    agg: dict = {}
    for uid, st, due in rows:
        d = agg.setdefault(uid, {"total": 0, "completed": 0, "open": 0, "overdue": 0, "submitted": 0})
        d["total"] += 1
        if st == "completed":
            d["completed"] += 1
        else:
            d["open"] += 1
            if st == "submitted":
                d["submitted"] += 1
            if due and due < today:
                d["overdue"] += 1
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(agg)))} if agg else {}
    out = [{"assignee_id": str(k), "assignee_name": names.get(k), **v,
            "completion_pct": round(v["completed"] * 100 / v["total"]) if v["total"] else None} for k, v in agg.items()]
    return sorted(out, key=lambda r: (-r["open"], r["assignee_name"] or ""))


def mark_section_activity(db: Session, s: Scenario, section: str, cu: CurrentUser) -> None:
    """Called after any save of a section: clear its verification, move the user's assignments to in progress."""
    db.execute(delete(SectionVerification).where(SectionVerification.scenario_id == s.id,
                                                 SectionVerification.section_code == section))
    ids = db.scalars(select(Assignment.id).join(AssignmentSection, AssignmentSection.assignment_id == Assignment.id)
                     .where(Assignment.scenario_id == s.id, Assignment.assignee_id == cu.id,
                            Assignment.status.in_(("new", "returned")), AssignmentSection.section_code == section))
    ids = list(ids)
    if ids:
        db.execute(update(Assignment).where(Assignment.id.in_(ids)).values(status="in_progress", updated_at=utcnow(),
                                                                          version=Assignment.version + 1)
                   .execution_options(synchronize_session=False))


# ------------------------------------------------------------------ workflow transitions
def _history(db, s, action, from_status, cu, comment, pct=None):
    db.add(WorkflowHistory(scenario_id=s.id, action=action, from_status=from_status, to_status=s.data_status,
                           user_id=cu.id, comment=comment, completeness_pct=pct))


def _assignees(db: Session, s: Scenario, statuses) -> list[Assignment]:
    return list(db.scalars(select(Assignment).where(Assignment.scenario_id == s.id, Assignment.archived_at.is_(None),
                                                    Assignment.status.in_(statuses))))


def allowed_actions(db: Session, cu: CurrentUser, s: Scenario) -> dict:
    st = s.data_status
    arch = s.archived_at is not None
    can_submit = False
    if not arch and st in ("not_started", "in_progress", "returned"):
        if cu.has("scenarios.edit"):
            can_submit = True
        elif cu.has("workflow.submit") and access.assigned_sections(cu, s) & (EDIT_SECTIONS | {"attachments"}):
            can_submit = True
    editable = st in ("not_started", "in_progress", "returned")
    return {
        "submit": can_submit,
        # 2.1.0 (personal use): withdraw a submission, and approve in one step straight from data entry
        "withdraw": not arch and st == "pending_review" and (cu.has("scenarios.edit") or cu.has("workflow.submit")),
        "return": not arch and st == "pending_review" and cu.has("workflow.return"),
        "forward": not arch and st == "pending_review" and cu.has("workflow.review"),
        "approve": not arch and (st == "pending_review" or editable) and cu.has("workflow.approve"),
        "reopen": not arch and st == "approved" and cu.has("workflow.reopen"),
        "verify": not arch and st != "approved" and cu.has("workflow.review"),
        "comment": not arch and (cu.has("workflow.review") or cu.has("scenarios.edit") or bool(access.assigned_sections(cu, s))),
    }


def transition(db: Session, s: Scenario, action: str, comment: str | None, version: int, cu: CurrentUser,
               ip: str | None) -> Scenario:
    access.ensure_view(cu, s)
    if s.version != version:
        raise Conflict("تغيرت البطاقة منذ فتحها. يرجى التحديث ثم إعادة المحاولة.", code="version_conflict")
    acts = allowed_actions(db, cu, s)
    if not acts.get(action):
        raise Forbidden("لا يمكن تنفيذ هذا الإجراء على البطاقة في حالتها الحالية أو بصلاحياتك.")
    comment = (comment or "").strip() or None  # 2.1.0: the note is optional everywhere
    c = completeness.compute(db, s)
    pct = c["overall_pct"]
    prev = s.data_status
    link = _link(s)
    if action == "submit":
        s.data_status = "pending_review"
        for a in _assignees(db, s, ("new", "in_progress", "returned")):
            a.status, a.updated_by = "submitted", cu.id
        targets = {u.id for u in users_with(db, "workflow.review", "workflow.approve")}
        targets |= {a.created_by for a in _assignees(db, s, ("submitted",)) if a.created_by}
        missing = len(c["missing"])
        body = f"أرسلها {cu.user.full_name}. نسبة الاكتمال {pct if pct is not None else '—'}٪" + \
               (f"، وتوجد {missing} حقول ناقصة." if missing else ".")
        for uid in targets - {cu.id}:
            notify(db, uid, "workflow_submit", "بطاقة بانتظار المراجعة: " + s.name_ar[:150], body, link=link,
                   entity_type="scenario", entity_id=s.id)
    elif action == "return":
        s.data_status = "returned"
        recipients = set()
        for a in _assignees(db, s, ("submitted", "in_progress", "new")):
            a.status, a.reviewer_notes, a.updated_by = "returned", comment, cu.id
            a.due_soon_sent_at = a.overdue_sent_at = None
            recipients.add(a.assignee_id)
        last = db.scalar(select(WorkflowHistory.user_id).where(WorkflowHistory.scenario_id == s.id,
                                                               WorkflowHistory.action == "submit")
                         .order_by(WorkflowHistory.occurred_at.desc()).limit(1))
        if last:
            recipients.add(last)
        for uid in recipients - {cu.id}:
            notify(db, uid, "workflow_return", "أعيدت البطاقة للتعديل: " + s.name_ar[:150], comment, link=link,
                   entity_type="scenario", entity_id=s.id)
    elif action == "withdraw":
        s.data_status = "in_progress"
        for a in _assignees(db, s, ("submitted",)):
            a.status, a.updated_by = "in_progress", cu.id
        comment = comment or "سحب الإرسال"
    elif action == "forward":
        for u in users_with(db, "workflow.approve"):
            if u.id != cu.id:
                notify(db, u.id, "workflow_forward", "بطاقة مرفوعة للاعتماد: " + s.name_ar[:150],
                       f"رفعها المراجع {cu.user.full_name}." + (f" {comment}" if comment else ""), link=link,
                       entity_type="scenario", entity_id=s.id)
    elif action == "approve":
        s.data_status = "approved"
        db.add(Approval(scenario_id=s.id, approved_by=cu.id, comment=comment, completeness_pct=pct,
                        verification_pct=c["verified_pct"]))
        recipients = set()
        for a in _assignees(db, s, ("new", "in_progress", "submitted", "returned")):
            a.status, a.completed_at, a.updated_by = "completed", utcnow(), cu.id
            recipients.add(a.assignee_id)
        for uid in recipients - {cu.id}:
            notify(db, uid, "workflow_approve", "اعتمدت البطاقة: " + s.name_ar[:150],
                   "أغلقت مهام الحصر المرتبطة بها.", link=link, entity_type="scenario", entity_id=s.id)
    elif action == "reopen":
        s.data_status = "in_progress"
        ap = db.scalar(select(Approval).where(Approval.scenario_id == s.id, Approval.revoked_at.is_(None))
                       .order_by(Approval.approved_at.desc()).limit(1))
        if ap:
            ap.revoked_at, ap.revoked_by, ap.revoke_reason = utcnow(), cu.id, comment
    s.updated_by = cu.id
    _history(db, s, "return" if action == "withdraw" else action, prev, cu, comment, pct)
    audit.record(db, action, user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
        entity_label=_label(s), changes={"workflow": action, "from": prev, "to": s.data_status,
                                         "comment": comment, "completeness_pct": pct})
    db.commit()
    return s


def history(db: Session, s: Scenario) -> list[dict]:
    rows = db.execute(select(WorkflowHistory, User.full_name).join(User, User.id == WorkflowHistory.user_id)
                      .where(WorkflowHistory.scenario_id == s.id).order_by(WorkflowHistory.occurred_at.desc())).all()
    return [{"action": h.action, "from_status": h.from_status, "to_status": h.to_status, "user_name": n,
             "comment": h.comment, "completeness_pct": h.completeness_pct, "occurred_at": h.occurred_at.isoformat()}
            for h, n in rows]


# ------------------------------------------------------------------ comments
def comments(db: Session, s: Scenario) -> list[dict]:
    from sqlalchemy.orm import aliased
    A, R = aliased(User), aliased(User)
    rows = db.execute(select(ReviewComment, A.full_name, R.full_name).outerjoin(A, A.id == ReviewComment.created_by)
                      .outerjoin(R, R.id == ReviewComment.resolved_by)
                      .where(ReviewComment.scenario_id == s.id, ReviewComment.archived_at.is_(None))
                      .order_by(ReviewComment.resolved_at.is_not(None), ReviewComment.created_at.desc())).all()
    return [{"id": str(c.id), "section_code": c.section_code, "field_name": c.field_name, "comment": c.comment,
             "author_name": a, "created_at": c.created_at.isoformat(), "created_by": str(c.created_by),
             "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None, "resolved_by_name": r,
             "version": c.version} for c, a, r in rows]


def add_comment(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None) -> ReviewComment:
    access.ensure_view(cu, s)
    if not allowed_actions(db, cu, s)["comment"]:
        raise Forbidden("ليست لديك صلاحية إضافة ملاحظات على هذه البطاقة.")
    c = ReviewComment(scenario_id=s.id, section_code=data.section_code, field_name=data.field_name,
                      comment=data.comment, created_by=cu.id, updated_by=cu.id)
    db.add(c)
    db.flush()
    audit.record(db, "create", user=cu.user, ip=ip, entity_type="review_comment", entity_id=c.id,
                 entity_label=s.reference_no, changes={"section": data.section_code, "comment": data.comment[:500]})
    if cu.has("workflow.review"):
        for a in _assignees(db, s, ("new", "in_progress", "returned", "submitted")):
            secs = _sections_of(db, a.id)
            if a.assignee_id != cu.id and (data.section_code is None or data.section_code in secs):
                notify(db, a.assignee_id, "review_comment", "ملاحظة مراجعة على: " + s.name_ar[:150],
                       data.comment[:300], link=_link(s, data.section_code), entity_type="scenario", entity_id=s.id)
    db.commit()
    return c


def resolve_comment(db: Session, s: Scenario, c: ReviewComment, resolved: bool, cu: CurrentUser, ip: str | None):
    access.ensure_view(cu, s)
    acts = allowed_actions(db, cu, s)
    if not (acts["comment"]):
        raise Forbidden("ليست لديك صلاحية على هذه الملاحظة.")
    c.resolved_at, c.resolved_by = (utcnow(), cu.id) if resolved else (None, None)
    c.updated_by = cu.id
    audit.record(db, "update", user=cu.user, ip=ip, entity_type="review_comment", entity_id=c.id,
                 entity_label=s.reference_no, changes={"resolved": resolved})
    db.commit()


# ------------------------------------------------------------------ field flags & verification
def set_flag(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None) -> None:
    if (data.section_code, data.field_name) not in completeness.FIELD_LABELS:
        raise AppError("الحقل غير معروف ضمن الحقول المطلوبة.", code="unknown_field", status_code=422)
    access.ensure_edit_section(cu, s, data.section_code)
    existing = db.scalar(select(ScenarioFieldFlag).where(
        ScenarioFieldFlag.scenario_id == s.id, ScenarioFieldFlag.section_code == data.section_code,
        ScenarioFieldFlag.field_name == data.field_name))
    before = existing.flag if existing else None
    if data.flag is None:
        if existing:
            db.delete(existing)
    elif existing:
        existing.flag, existing.note, existing.set_by, existing.set_at = data.flag, data.note, cu.id, utcnow()
    else:
        db.add(ScenarioFieldFlag(scenario_id=s.id, section_code=data.section_code, field_name=data.field_name,
                                 flag=data.flag, note=data.note, set_by=cu.id))
    mark_section_activity(db, s, data.section_code, cu)
    audit.record(db, "update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id, entity_label=_label(s),
                 changes={"field_flag": f"{data.section_code}.{data.field_name}", "from": before, "to": data.flag})
    db.commit()


def verify_section(db: Session, s: Scenario, section: str, verified: bool, cu: CurrentUser, ip: str | None) -> None:
    access.ensure_view(cu, s)
    if not allowed_actions(db, cu, s)["verify"]:
        raise Forbidden("ليست لديك صلاحية التحقق من البيانات في حالة البطاقة الحالية.")
    if section not in completeness.REQUIRED:
        raise AppError("قسم غير معروف.", code="unknown_section", status_code=422)
    row = db.get(SectionVerification, (s.id, section))
    if verified and row is None:
        db.add(SectionVerification(scenario_id=s.id, section_code=section, verified_by=cu.id))
    elif not verified and row is not None:
        db.delete(row)
    audit.record(db, "update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id, entity_label=_label(s),
                 changes={"verified_section": section, "verified": verified})
    db.commit()


# ------------------------------------------------------------------ due-date notifications
_last_due_run = 0.0


def run_due_notifications(db: Session, force: bool = False) -> dict:
    """Notify assignees about tasks due within 2 days and overdue tasks (each once). Throttled per process."""
    global _last_due_run
    if not force and time.monotonic() - _last_due_run < 300:
        return {"skipped": True}
    _last_due_run = time.monotonic()
    today = today_local()
    open_states = ("new", "in_progress", "returned")
    soon = list(db.scalars(select(Assignment).where(
        Assignment.archived_at.is_(None), Assignment.status.in_(open_states), Assignment.due_soon_sent_at.is_(None),
        Assignment.due_date.is_not(None), Assignment.due_date >= today, Assignment.due_date <= today + timedelta(days=2))))
    late = list(db.scalars(select(Assignment).where(
        Assignment.archived_at.is_(None), Assignment.status.in_(open_states), Assignment.overdue_sent_at.is_(None),
        Assignment.due_date.is_not(None), Assignment.due_date < today)))
    now = utcnow()
    for a in soon:
        s = db.get(Scenario, a.scenario_id)
        if s.archived_at:
            continue
        secs = [x for x in _sections_of(db, a.id) if x in completeness.REQUIRED]
        pct = completeness.section_pct(db, s, secs) if secs else None
        body = f"{a.assignment_no} – الموعد المستهدف {a.due_date.isoformat()}" + (
            f". نسبة اكتمال أقسامك {pct}٪ وتوجد بيانات ناقصة." if pct is not None and pct < 100 else ".")
        notify(db, a.assignee_id, "assignment_due_soon", "اقترب موعد تكليف: " + s.name_ar[:150], body,
               link=_link(s), entity_type="assignment", entity_id=a.id)
        db.execute(update(Assignment).where(Assignment.id == a.id).values(due_soon_sent_at=now)
                   .execution_options(synchronize_session=False))
    for a in late:
        s = db.get(Scenario, a.scenario_id)
        if s.archived_at:
            continue
        for uid in {a.assignee_id, a.created_by} - {None}:
            notify(db, uid, "assignment_overdue", "تكليف متأخر: " + s.name_ar[:150],
                   f"{a.assignment_no} – تجاوز الموعد المستهدف {a.due_date.isoformat()}.", link="#/assignments",
                   entity_type="assignment", entity_id=a.id)
        db.execute(update(Assignment).where(Assignment.id == a.id).values(overdue_sent_at=now)
                   .execution_options(synchronize_session=False))
    from app.services.evaluations import run_review_notifications
    reviews = run_review_notifications(db)
    from app.services.pipeline import run_notifications as run_process_notifications
    process = run_process_notifications(db)
    from app.services.reminders import run as run_reminders
    reminders = run_reminders(db)
    db.commit()
    return {"due_soon": len(soon), "overdue": len(late), **reviews, **process, **reminders}
