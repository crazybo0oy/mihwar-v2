"""Scenario lifecycle (2.0.0 batch 1 = process 1, design request).

Three separate dimensions, never mixed:
- lifecycle_stage (here)        : where the scenario is in its journey (request -> study -> decision -> ...)
- data_status (services/workflow): card documentation status (accuracy/completeness review). Untouched.
- operational_status_id          : once in service, does it run?

Batch-1 transitions (anything else is refused):
  new_request  --start_study-->  under_study                       [requests.study]
  under_study  --approve------>  approved_for_execution            [requests.approve] (+ SoD rule)
  under_study  --reject------->  rejected   (reason required)      [requests.approve]
  under_study  --defer-------->  deferred   (reason required)      [requests.approve]
  deferred     --resume------->  under_study                       [requests.approve]
  new_request / under_study / deferred / approved_for_execution --cancel--> cancelled (reason) [requests.approve]
  any --override--> any (administrator manual correction, reason required)  [settings.manage]
Later stages (in_development, acceptance, in_service) are set by later batches.

Request stages (REQUEST_STAGES) are excluded from the existing KPIs, dashboard and reports (analytics.dataset).

The request tab and the decision are NOT blocked by the approved-card lock (data_status == approved): they are
process records, governed by their own permissions. Archived scenarios stay read-only.

Separation of duties (system setting `sod_request_approval`): off | warn (default) | enforce. "Self" means the
approver registered the card (scenarios.created_by) or prepared the initial study (scenario_requests.study_by).
- off: allowed, still flagged self_approved for the record.
- warn: allowed only with a written self_approval_reason; flagged self_approved (listed in the registry filter).
- enforce: refused.
"""
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import set_committed_value

from app.core.errors import AppError, Conflict, Forbidden
from app.models.base import utcnow
from app.models.identity import User
from app.models.lifecycle import ScenarioRequest, ScenarioStageHistory
from app.models.organization import ReferenceData
from app.models.scenario import LIFECYCLE_STAGES, Scenario
from app.models.system import SystemSetting
from app.security.deps import CurrentUser
from app.services import audit

REQUEST_STAGES = ("new_request", "under_study", "rejected", "deferred", "cancelled")
# 2.1.0 (personal use): the request & study tab stays editable in every stage (every change is audited)
EDITABLE_REQUEST_STAGES = LIFECYCLE_STAGES
STAGE_BY_STATUS = {"in_development": "in_development", "in_testing": "acceptance"}
SOD_KEY = "sod_request_approval"
SOD_MODES = ("off", "warn", "enforce")

# action -> (allowed from-stages, to-stage, permission, reason required)
TRANSITIONS: dict[str, tuple[tuple[str, ...], str, str, bool]] = {
    "start_study": (("new_request",), "under_study", "requests.study", False),
    # 2.1.0: "quick request" = decide straight from new_request; reasons are optional
    "approve": (("new_request", "under_study"), "approved_for_execution", "requests.approve", False),
    "reject": (("new_request", "under_study"), "rejected", "requests.approve", False),
    "defer": (("new_request", "under_study"), "deferred", "requests.approve", False),
    "resume": (("deferred",), "under_study", "requests.approve", False),
    "cancel": (("new_request", "under_study", "deferred", "approved_for_execution"), "cancelled",
               "requests.approve", False),
}
# 2.1.0: one step back / one step forward (skip) on design-request cards; reason optional, always in the history
BACK = {"under_study": "new_request", "approved_for_execution": "under_study", "rejected": "under_study",
        "deferred": "under_study", "cancelled": "under_study", "in_development": "approved_for_execution",
        "acceptance": "in_development", "in_service": "acceptance"}
FORWARD = {"approved_for_execution": "in_development", "in_development": "acceptance", "acceptance": "in_service"}
MOVE_PERM = "requests.approve"
DECISION_OF = {"approve": "approved", "reject": "rejected", "defer": "deferred"}


def is_request_stage(stage: str | None) -> bool:
    return stage in REQUEST_STAGES


def inventory_stage(db: Session, operational_status_id) -> str:
    """Stage of an existing (inventory) scenario, mapped from its operational status."""
    if not operational_status_id:
        return "in_service"
    code = db.scalar(select(ReferenceData.code).where(ReferenceData.id == operational_status_id))
    return STAGE_BY_STATUS.get(code, "in_service")


def sod_mode(db: Session) -> str:
    v = db.scalar(select(SystemSetting.value).where(SystemSetting.key == SOD_KEY))
    return v if v in SOD_MODES else "off"


def set_sod_mode(db: Session, mode: str, cu: CurrentUser, ip: str | None) -> str:
    if mode not in SOD_MODES:
        raise AppError("قيمة غير صحيحة لإعداد فصل المهام.", code="invalid_setting", status_code=422)
    row = db.get(SystemSetting, SOD_KEY)
    before = row.value if row else None
    if row is None:
        row = SystemSetting(key=SOD_KEY, value=mode, value_type="string", group_code="workflow",
                            label_ar="فصل المهام في اعتماد طلبات التصميم", is_public=False)
        db.add(row)
    row.value, row.updated_by = mode, cu.id
    if before != mode:
        audit.record(db, "settings_change", user=cu.user, ip=ip, entity_type="system_settings",
                     entity_label="فصل المهام", changes={SOD_KEY: {"from": before, "to": mode}})
    db.commit()
    return mode


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def record_history(db: Session, s: Scenario, from_stage, to_stage: str, action: str, user_id=None,
                   reason: str | None = None) -> None:
    db.add(ScenarioStageHistory(scenario_id=s.id, from_stage=from_stage, to_stage=to_stage, action=action,
                                reason=reason, user_id=user_id))


def _set_stage(db: Session, s: Scenario, stage: str, cu: CurrentUser) -> None:
    """Change the stage without bumping the scenario's optimistic-lock version (open forms stay valid)."""
    values = {"lifecycle_stage": stage, "updated_at": utcnow(), "updated_by": cu.id}
    db.execute(update(Scenario).where(Scenario.id == s.id).values(**values).execution_options(synchronize_session=False))
    for k, v in values.items():
        set_committed_value(s, k, v)


def _lock(db: Session, s: Scenario) -> str:
    """Row lock so two concurrent decisions cannot both pass the from-stage check."""
    return db.scalar(select(Scenario.lifecycle_stage).where(Scenario.id == s.id).with_for_update())


def _check_version(row: ScenarioRequest | None, version: int) -> None:
    current = row.version if row else 0
    if current != version:
        raise Conflict("تم تعديل بيانات الطلب من مستخدم آخر. يرجى تحديث البطاقة وإعادة المحاولة.",
                       code="version_conflict")


def is_self(s: Scenario, req: ScenarioRequest | None, cu: CurrentUser) -> bool:
    return cu.id in {s.created_by, req.study_by if req else None} - {None}


# ------------------------------------------------------------------ request tab
REQUEST_FIELDS = ("request_date", "request_ref_no", "requester_name", "requester_contact", "desired_date",
                  "idea_summary", "initial_study", "study_date", "feasibility", "est_duration_days",
                  "est_effort_days", "resources", "risks", "tech_requirements", "tech_attendees", "tech_tools",
                  "tech_approach")


def save_request(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None) -> None:
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    stage = _lock(db, s)
    if stage not in EDITABLE_REQUEST_STAGES:
        raise Conflict("لا يمكن تعديل بيانات الطلب بعد اتخاذ القرار أو خارج مرحلة الطلب.", code="request_locked")
    row = db.get(ScenarioRequest, s.id)
    _check_version(row, data.version)
    from app.services.scenarios import row_dict
    before = row_dict(row) if row else {}
    if row is None:
        row = ScenarioRequest(scenario_id=s.id, created_by=cu.id)
        db.add(row)
    values = data.model_dump(exclude={"version"})
    study_changed = (values.get("initial_study") or None) != (before.get("initial_study") or None) or \
        (values.get("feasibility") or None) != (before.get("feasibility") or None)
    for k, v in values.items():
        setattr(row, k, v)
    if study_changed and (row.initial_study or row.feasibility):
        row.study_by = cu.id  # the study is attributed to whoever wrote it (used by the SoD rule)
        if row.study_date is None:
            from app.services.workflow import today_local
            row.study_date = today_local()
    row.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, row_dict(row))
    for k in ("version", "updated_at", "updated_by", "created_at", "created_by"):
        changes.pop(k, None)
    if changes:
        audit.record(db, "update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=_label(s), changes={"section": "request", **changes})
    db.commit()


# ------------------------------------------------------------------ transitions
def transition(db: Session, s: Scenario, action: str, cu: CurrentUser, ip: str | None, *, version: int,
               reason: str | None = None, priority_id=None, self_approval_reason: str | None = None,
               review_date=None) -> None:
    if action in ("back", "advance"):
        return move(db, s, action, cu, ip, reason)
    if action not in TRANSITIONS:
        raise AppError("إجراء غير معروف.", code="invalid_action", status_code=422)
    sources, target, perm, need_reason = TRANSITIONS[action]
    if not cu.has(perm):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    stage = _lock(db, s)
    if stage not in sources:
        raise Conflict("لا يمكن تنفيذ هذا الإجراء في المرحلة الحالية للسيناريو.", code="invalid_transition")
    reason = (reason or "").strip() or None
    if need_reason and not reason:
        raise AppError("السبب مطلوب لهذا الإجراء.", code="reason_required", status_code=422)
    if review_date is not None:
        from app.services.workflow import today_local
        if action != "defer":
            raise AppError("تاريخ المراجعة يحدد عند التأجيل فقط.", code="review_date_defer_only", status_code=422)
        if review_date <= today_local():
            raise AppError("تاريخ مراجعة الطلب المؤجل يجب أن يكون بعد اليوم.", code="invalid_review_date",
                           status_code=422)
    row = db.get(ScenarioRequest, s.id)
    _check_version(row, version)
    if row is None:
        row = ScenarioRequest(scenario_id=s.id, created_by=cu.id, updated_by=cu.id)
        db.add(row)
        db.flush()

    extra: dict = {}
    if action == "defer":
        row.review_date = review_date  # optional; a reminder is sent when it is reached
        if review_date:
            extra["review_date"] = review_date.isoformat()
    elif action in ("resume", "cancel", "approve", "reject"):
        row.review_date = None
    if action == "approve":
        mode = sod_mode(db)
        self_ = is_self(s, row, cu)
        sar = (self_approval_reason or "").strip() or None
        if self_ and mode == "enforce":
            raise Forbidden("فصل المهام مفعل: لا يجوز لمن سجل الطلب أو أعد دراسته أن يعتمده.", code="sod_enforced")
        if self_ and mode == "warn" and (not sar or len(sar) < 5):
            raise Conflict("أنت من سجل هذا الطلب أو أعد دراسته. اكتب سند الاعتماد الذاتي للمتابعة.",
                           code="self_approval_reason_required")
        row.self_approved = self_
        row.self_approval_reason = sar if self_ else None
        row.sod_mode = mode
        extra = {"self_approved": self_, "sod_mode": mode}
        if self_ and sar:
            extra["self_approval_reason"] = sar
    if action in DECISION_OF:
        row.decision = DECISION_OF[action]
        row.decision_reason = reason
        row.decided_by = cu.id
        row.decided_at = utcnow()
        if action != "approve":
            row.self_approved, row.self_approval_reason, row.sod_mode = False, None, None
    elif action == "resume":
        row.decision = None  # back to study: the previous (deferral) decision stays in the stage history
    elif action == "start_study" and row.study_date is None:
        from app.services.workflow import today_local
        row.study_date = today_local()
    row.updated_by = cu.id
    row.updated_at = utcnow()

    if priority_id and action == "approve":
        item = db.get(ReferenceData, priority_id)
        if item is None or item.category != "priority" or not item.is_active:
            raise AppError("قيمة غير صحيحة للأولوية.", code="invalid_reference", status_code=422)
        if s.priority_id != item.id:
            extra["priority"] = {"from": str(s.priority_id) if s.priority_id else None, "to": str(item.id)}
            db.execute(update(Scenario).where(Scenario.id == s.id).values(priority_id=item.id)
                       .execution_options(synchronize_session=False))
            set_committed_value(s, "priority_id", item.id)

    _set_stage(db, s, target, cu)
    record_history(db, s, stage, target, action, cu.id, reason)
    audit.record(db, f"stage_{action}", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=_label(s), changes={"lifecycle_stage": {"from": stage, "to": target},
                                                   **({"reason": reason} if reason else {}), **extra})
    db.commit()


def move(db: Session, s: Scenario, action: str, cu: CurrentUser, ip: str | None, reason: str | None) -> None:
    """2.1.0: one step back or forward on a design-request card (reason optional; recorded in the history)."""
    if not cu.has(MOVE_PERM):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    if s.origin != "request":
        raise Conflict("الرجوع والتخطي متاحان لطلبات التصميم فقط.", code="invalid_transition")
    stage = _lock(db, s)
    target = (BACK if action == "back" else FORWARD).get(stage)
    if target is None:
        raise Conflict("لا يمكن تنفيذ هذا الإجراء في المرحلة الحالية للسيناريو.", code="invalid_transition")
    reason = (reason or "").strip() or None
    row = db.get(ScenarioRequest, s.id)
    if row is not None and target in ("new_request", "under_study"):
        row.decision, row.review_date, row.updated_by = None, None, cu.id  # the old decision stays in the history
    if action == "back" and stage == "in_service":
        # 2.1.0: stepping back from service cancels the handover record, so the scenario can be handed over again
        from app.models.development import ScenarioHandover
        for h in db.scalars(select(ScenarioHandover).where(ScenarioHandover.scenario_id == s.id,
                                                           ScenarioHandover.change_req_id.is_(None),
                                                           ScenarioHandover.archived_at.is_(None))):
            h.archived_at, h.archived_by = utcnow(), cu.id
            from app.models.development import ScenarioVersion
            for v in db.scalars(select(ScenarioVersion).where(ScenarioVersion.scenario_id == s.id,
                                                              ScenarioVersion.source == "handover",
                                                              ScenarioVersion.version_label == h.version_label)):
                db.delete(v)  # the release recorded by this handover is withdrawn with it
            audit.record(db, "handover_cancel", user=cu.user, ip=ip, entity_type="handover", entity_id=h.id,
                         entity_label=_label(s), changes={"reason": reason or "رجوع من التسليم"})
    _set_stage(db, s, target, cu)
    record_history(db, s, stage, target, action, cu.id, reason)
    audit.record(db, f"stage_{action}", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=_label(s), changes={"lifecycle_stage": {"from": stage, "to": target},
                                                   **({"reason": reason} if reason else {})})
    db.commit()


def override(db: Session, s: Scenario, stage: str, reason: str | None, cu: CurrentUser, ip: str | None) -> None:
    """Administrator manual stage correction (always with a reason, always logged)."""
    if stage not in LIFECYCLE_STAGES:
        raise AppError("مرحلة غير معروفة.", code="invalid_stage", status_code=422)
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise AppError("السبب مطلوب لتعديل المرحلة يدويا.", code="reason_required", status_code=422)
    current = _lock(db, s)
    if current == stage:
        raise Conflict("السيناريو في هذه المرحلة أصلا.", code="same_stage")
    _set_stage(db, s, stage, cu)
    record_history(db, s, current, stage, "override", cu.id, reason)
    audit.record(db, "stage_override", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=_label(s), changes={"lifecycle_stage": {"from": current, "to": stage}, "reason": reason})
    db.commit()


def sync_inventory_stage(db: Session, s: Scenario, cu: CurrentUser) -> None:
    """Inventory cards: keep the stage consistent when the operational status is edited (no commit here)."""
    if s.origin != "inventory" or s.lifecycle_stage not in ("in_service", "in_development", "acceptance"):
        return
    target = inventory_stage(db, s.operational_status_id)
    if target != s.lifecycle_stage:
        current = s.lifecycle_stage
        _set_stage(db, s, target, cu)
        record_history(db, s, current, target, "status_sync", cu.id, "تحديث الحالة التشغيلية")


# ------------------------------------------------------------------ card payload
def history(db: Session, s: Scenario) -> list[dict]:
    rows = db.execute(select(ScenarioStageHistory, User.full_name)
                      .outerjoin(User, User.id == ScenarioStageHistory.user_id)
                      .where(ScenarioStageHistory.scenario_id == s.id)
                      .order_by(ScenarioStageHistory.occurred_at.desc())).all()
    return [{"action": h.action, "from_stage": h.from_stage, "to_stage": h.to_stage, "reason": h.reason,
             "user_name": n, "occurred_at": h.occurred_at.isoformat()} for h, n in rows]


def card_block(db: Session, s: Scenario, cu: CurrentUser) -> dict:
    from app.services.access import can_view
    from app.services.development import tab_mode
    from app.services.scenarios import row_dict
    row = db.get(ScenarioRequest, s.id)
    data = row_dict(row) if row else {"version": 0}
    names = {}
    ids = {x for x in ((row.study_by, row.decided_by) if row else ()) if x}
    if ids:
        names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))}
    if row:
        data["study_by_name"] = names.get(row.study_by)
        data["decided_by_name"] = names.get(row.decided_by)
    stage = s.lifecycle_stage
    live = s.archived_at is None and can_view(cu, s)
    actions = {a: live and stage in src and cu.has(perm) for a, (src, _t, perm, _r) in TRANSITIONS.items()}
    req_card = live and s.origin == "request" and cu.has(MOVE_PERM)
    actions["back"] = req_card and stage in BACK
    actions["advance"] = req_card and stage in FORWARD
    actions["edit_request"] = live and stage in EDITABLE_REQUEST_STAGES and cu.has("requests.study")
    actions["override"] = live and cu.has("settings.manage")
    mode = sod_mode(db)
    return {
        "stage": stage, "origin": s.origin, "is_request": is_request_stage(stage),
        "request": data, "actions": actions, "history": history(db, s),
        "sod": {"mode": mode, "is_self": is_self(s, row, cu)},
        "dev_tab": tab_mode(s),
    }

