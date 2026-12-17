"""Reminders across the three processes (release 2.0.0, owner-approved list). In-app notifications only.

Two kinds:
- time-based rules, run by `run()` inside the same periodic job as the b5 process notifications
  (workflow.run_due_notifications: on GET /api/notifications and the assignments pages, throttled to once per
  5 minutes per process, or `python -m app.cli notify-due`);
- event rules, called by the service that records the event (meeting close, phase test, SRS approval, handover).

De-duplication is the b5 rule: an existing notification with the same type_code and entity_id suppresses a repeat,
so no new columns are needed. When an item can legitimately come back (a new desired date, a new deferral date, a
meeting moved to another day, a draft edited then left again, a new usage gap), the date is part of entity_id
("<uuid>:<YYYY-MM-DD>", <= 47 characters), so the new occurrence is notified once again.

Recipients are never "everyone with a permission": a permission holder is only notified about a scenario they can
see (scenarios.view_all, or scenarios.view_assigned + registrar / assignee), the same rule as access.can_view.
Viewers (no process permission) are never notified. Demo scenarios (is_demo) are skipped.

Thresholds are system settings (group "reminders") with defaults below, edited in Settings -> Requests & reminders.
"""
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.development import ScenarioHandover, ScenarioMeeting, ScenarioPlan, ScenarioPlanPhase
from app.models.evaluation import ChangeRequestHistory
from app.models.evaluation import ImprovementOpportunity as CR
from app.models.identity import Permission, Role, RolePermission, User, UserRole
from app.models.lifecycle import ScenarioRequest, ScenarioStageHistory
from app.models.scenario import Scenario, ScenarioUsageRecord
from app.models.srs import SrsDocument
from app.models.system import Notification, SystemSetting
from app.models.workflow import Assignment
from app.security.deps import CurrentUser
from app.services.notifications import notify

# key -> (default days, min, max, Arabic label, English label)
SETTINGS: dict[str, tuple[int, int, int, str, str]] = {
    "reminder_study_start_days": (3, 1, 365, "طلب مسجل لم تبدأ دراسته بعد (يوم)", "Registered request, study not started after (days)"),
    "reminder_desired_date_days": (7, 1, 365, "اقتراب التاريخ المرغوب للجهة الطالبة قبل (يوم)", "Requesting entity's desired date approaching, days before"),
    "reminder_meeting_before_days": (1, 1, 30, "تذكير بالاجتماع قبل موعده (يوم)", "Meeting reminder, days before"),
    "reminder_meeting_open_days": (3, 1, 365, "اجتماع انعقد ولم يغلق بعد (يوم)", "Meeting held but not closed after (days)"),
    "reminder_phase_ending_days": (3, 1, 365, "اقتراب نهاية مرحلة الخطة قبل (يوم)", "Plan phase ending, days before"),
    "reminder_srs_stale_days": (14, 1, 365, "مسودة وثيقة المتطلبات لم تحدث منذ (يوم)", "SRS draft not updated for (days)"),
    "reminder_handover_days": (7, 1, 365, "قبول ناجح دون تسليم بعد (يوم)", "Acceptance passed, no handover after (days)"),
    "reminder_change_wait_days": (7, 1, 365, "طلب تعديل ينتظر دراسة الأثر أو القرار أكثر من (يوم)", "Change request waiting for impact study or decision (days)"),
    "reminder_usage_gap_days": (90, 1, 730, "سيناريو في الخدمة دون سجل استخدام منذ (يوم)", "In-service scenario without a usage record for (days)"),
}
TYPES = ("request_study_not_started", "request_desired_date", "request_deferral_review", "meeting_upcoming",
         "meeting_not_closed", "phase_ending_soon", "phase_awaiting_test", "srs_draft_stale", "handover_pending",
         "change_waiting", "change_close_missing", "usage_missing")
EVENT_TYPES = ("srs_ready_for_approval", "phase_test_failed", "srs_approved", "handover_done")
DEAD = ("rejected", "cancelled")
CR_DEAD = ("completed", "rejected", "cancelled")
PASSED = ("pass", "pass_with_notes")
ACCEPTED = ("accepted", "accepted_with_notes")
MEETING_AR = {"request": "اجتماع الطلب", "developers": "اجتماع المطورين", "requirements_approval": "اجتماع اعتماد المتطلبات",
              "acceptance_test": "اجتماع اختبار القبول", "other": "اجتماع"}


def _today() -> date:
    from app.services.workflow import today_local
    return today_local()


def _local(dt) -> date | None:
    from app.services.pipeline import local_date
    return local_date(dt)


def _link(s, tab: str, extra: str = "") -> str:
    return f"#/scenario?id={s.id}&tab={tab}{extra}"


# ------------------------------------------------------------------ settings
def values(db: Session) -> dict[str, int]:
    rows = dict(db.execute(select(SystemSetting.key, SystemSetting.value).where(SystemSetting.key.in_(list(SETTINGS)))).all())
    out = {}
    for k, (default, lo, hi, _a, _e) in SETTINGS.items():
        try:
            n = int(rows.get(k))
        except (TypeError, ValueError):
            n = default
        out[k] = n if lo <= n <= hi else default
    return out


def describe(db: Session) -> list[dict]:
    cur = values(db)
    return [{"key": k, "value": cur[k], "default": d, "min": lo, "max": hi, "label_ar": a, "label_en": e}
            for k, (d, lo, hi, a, e) in SETTINGS.items()]


def save(db: Session, data: dict, cu: CurrentUser, ip: str | None) -> dict[str, int]:
    """Validate every key (unknown key or out-of-range value -> 422); audited; the caller commits."""
    from app.core.errors import AppError
    from app.services import audit
    for k, v in data.items():
        if k not in SETTINGS:
            raise AppError("إعداد تذكير غير معروف.", code="unknown_setting", status_code=422)
        _d, lo, hi, _a, _e = SETTINGS[k]
        if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
            raise AppError(f"قيمة غير صحيحة لإعداد التذكير (من {lo} إلى {hi}).", code="invalid_setting", status_code=422)
    changes = {}
    for k, v in data.items():
        row = db.get(SystemSetting, k)
        before = row.value if row else None
        if row is None:
            row = SystemSetting(key=k, value=str(v), value_type="int", group_code="reminders", label_ar=SETTINGS[k][3],
                                is_public=False)
            db.add(row)
        row.value, row.updated_by = str(v), cu.id
        if before != str(v):
            changes[k] = {"from": before, "to": str(v)}
    if changes:
        audit.record(db, "settings_change", user=cu.user, ip=ip, entity_type="system_settings",
                     entity_label="إعدادات التذكيرات", changes=changes)
    return values(db)


# ------------------------------------------------------------------ recipients (visibility-scoped)
class Audience:
    """Active users' permissions and the assignees of each scenario, loaded once per run."""

    def __init__(self, db: Session):
        self.db = db
        self.perms: dict = defaultdict(set)
        q = (select(User.id, Permission.code).join(UserRole, UserRole.user_id == User.id)
             .join(Role, Role.id == UserRole.role_id).join(RolePermission, RolePermission.role_id == Role.id)
             .join(Permission, Permission.id == RolePermission.permission_id)
             .where(Role.archived_at.is_(None), User.is_active.is_(True), User.archived_at.is_(None)))
        for uid, code in db.execute(q):
            self.perms[uid].add(code)
        self._assignees: dict | None = None
        self._roles: dict | None = None

    def assignees(self, sid) -> set:
        if self._assignees is None:
            self._assignees = defaultdict(set)
            for s_id, uid in self.db.execute(select(Assignment.scenario_id, Assignment.assignee_id).where(
                    Assignment.archived_at.is_(None), Assignment.status != "cancelled")):
                self._assignees[s_id].add(uid)
        return self._assignees.get(sid, set())

    def sees(self, uid, s: Scenario) -> bool:
        p = self.perms.get(uid)
        if not p:
            return False  # inactive, archived or without roles
        if "scenarios.view_all" in p:
            return True
        return "scenarios.view_assigned" in p and (uid == s.created_by or uid in self.assignees(s.id))

    def holders(self, perm: str, s: Scenario) -> set:
        return {uid for uid, p in self.perms.items() if perm in p and self.sees(uid, s)}

    def only_visible(self, ids, s: Scenario) -> set:
        return {u for u in ids if u and self.sees(u, s)}

    def programmers(self, s: Scenario) -> set:
        if self._roles is None:
            self._roles = defaultdict(set)
            for uid, code in self.db.execute(select(UserRole.user_id, Role.code).join(Role, Role.id == UserRole.role_id)
                                             .where(Role.archived_at.is_(None))):
                self._roles[uid].add(code)
        return {u for u in self.assignees(s.id) if "programmer" in self._roles.get(u, set()) and self.sees(u, s)}

    def named_in(self, text: str | None, s: Scenario) -> set:
        """Users whose full name is written in a meeting's attendees text (free text field)."""
        if not text:
            return set()
        names = dict(self.db.execute(select(User.id, User.full_name).where(User.id.in_(list(self.perms)))).all())
        return {uid for uid, n in names.items() if n and len(n.strip()) >= 3 and n.strip() in text and self.sees(uid, s)}


def _send(db, users, type_code, title, body, link, entity_type, entity_id) -> int:
    for uid in users:
        notify(db, uid, type_code, title[:200], body, link=link, entity_type=entity_type, entity_id=entity_id)
    return 1 if users else 0


# ------------------------------------------------------------------ time-based rules
def run(db: Session) -> dict:
    """All time-based reminders, each item once. Returns the number of items notified per type."""
    cfg = values(db)
    t = _today()
    sent = {(tc, e) for tc, e in db.execute(select(Notification.type_code, Notification.entity_id).where(
        Notification.type_code.in_(TYPES)))}
    aud = Audience(db)
    n = dict.fromkeys(TYPES, 0)
    scen = {s.id: s for s in db.scalars(select(Scenario).where(Scenario.archived_at.is_(None), Scenario.is_demo.is_(False)))}

    def fire(tc, key, users, title, body, link, etype):
        if (tc, key) in sent or not users:
            return
        sent.add((tc, key))
        n[tc] += _send(db, users, tc, title, body, link, etype, key)

    # 1-3: design requests
    reqs = {r.scenario_id: r for r in db.scalars(select(ScenarioRequest).where(ScenarioRequest.scenario_id.in_(list(scen))))} if scen else {}
    for s in scen.values():
        req = reqs.get(s.id)
        if s.origin != "request":
            continue
        start = (req.request_date if req and req.request_date else None) or _local(s.created_at)
        if s.lifecycle_stage == "new_request" and start and (t - start).days >= cfg["reminder_study_start_days"]:
            users = {s.created_by} | aud.holders("requests.study", s)
            fire("request_study_not_started", str(s.id), aud.only_visible(users, s) - {None},
                 "طلب لم تبدأ دراسته: " + s.name_ar[:150],
                 f"{s.reference_no} – مضى {(t - start).days} يوما منذ تاريخ الطلب {start.isoformat()} ولم تبدأ الدراسة.",
                 _link(s, "request"), "scenario")
        if (req and req.desired_date and s.lifecycle_stage not in ("in_service",) + DEAD
                and t <= req.desired_date <= t + timedelta(days=cfg["reminder_desired_date_days"])):
            users = aud.only_visible({s.created_by}, s) | aud.holders("requests.approve", s)
            fire("request_desired_date", f"{s.id}:{req.desired_date.isoformat()}", users,
                 "اقترب التاريخ المرغوب للجهة الطالبة: " + s.name_ar[:150],
                 f"{s.reference_no} – التاريخ المرغوب {req.desired_date.isoformat()} والسيناريو لم يدخل الخدمة بعد.",
                 _link(s, "request"), "scenario")
        if s.lifecycle_stage == "deferred" and req and req.review_date and req.review_date <= t:
            users = aud.holders("requests.approve", s) | aud.only_visible({s.created_by}, s)
            fire("request_deferral_review", f"{s.id}:{req.review_date.isoformat()}", users,
                 "حان موعد مراجعة طلب مؤجل: " + s.name_ar[:150],
                 f"{s.reference_no} – تاريخ المراجعة المحدد عند التأجيل {req.review_date.isoformat()}.",
                 _link(s, "request"), "scenario")

    # 4-5: open meetings
    crs = {c.id: c for c in db.scalars(select(CR).where(CR.archived_at.is_(None)))}
    live = {sid for sid, s in scen.items() if s.lifecycle_stage not in DEAD}
    for m in db.scalars(select(ScenarioMeeting).where(ScenarioMeeting.archived_at.is_(None),
                                                      ScenarioMeeting.status == "open")):
        s = scen.get(m.scenario_id)
        if s is None or s.id not in live or (m.change_req_id and crs.get(m.change_req_id) and crs[m.change_req_id].status in CR_DEAD):
            continue
        kind = MEETING_AR.get(m.meeting_type, "اجتماع")
        if t <= m.meeting_date <= t + timedelta(days=cfg["reminder_meeting_before_days"]):
            users = aud.only_visible({m.created_by}, s) | aud.named_in(m.attendees, s)
            fire("meeting_upcoming", f"{m.id}:{m.meeting_date.isoformat()}", users,
                 f"تذكير: {kind} بتاريخ {m.meeting_date.isoformat()}: " + s.name_ar[:120],
                 f"{s.reference_no} – {m.subject or kind}.", _link(s, "development"), "scenario_meeting")
        elif m.meeting_date < t and (t - m.meeting_date).days >= cfg["reminder_meeting_open_days"]:
            users = aud.only_visible({m.created_by}, s) | aud.holders(
                "acceptance.record" if m.meeting_type == "acceptance_test" else "development.manage", s)
            fire("meeting_not_closed", f"{m.id}:{m.meeting_date.isoformat()}", users,
                 f"{kind} لم يغلق بعد: " + s.name_ar[:150],
                 f"{s.reference_no} – انعقد في {m.meeting_date.isoformat()} ولم يغلق بمحضره بعد {(t - m.meeting_date).days} يوما.",
                 _link(s, "development"), "scenario_meeting")

    # 7-8: plan phases
    q = (select(ScenarioPlanPhase, ScenarioPlan.scenario_id, ScenarioPlan.change_req_id)
         .join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
         .where(ScenarioPlan.archived_at.is_(None), ScenarioPlanPhase.archived_at.is_(None)))
    for p, sid, cr_id in db.execute(q):
        s = scen.get(sid)
        if s is None or sid not in live or (cr_id and crs.get(cr_id) and crs[cr_id].status in CR_DEAD):
            continue
        if p.test_result in PASSED:
            continue
        if p.planned_end and t <= p.planned_end <= t + timedelta(days=cfg["reminder_phase_ending_days"]) and not p.actual_end:
            fire("phase_ending_soon", f"{p.id}:{p.planned_end.isoformat()}", aud.only_visible({p.responsible_id, p.created_by}, s),
                 "اقتربت نهاية مرحلة: " + s.name_ar[:150],
                 f"{p.name[:150]} – الموعد المخطط {p.planned_end.isoformat()} ولم تختبر بنجاح بعد.",
                 _link(s, "development"), "plan_phase")
        ended = p.actual_end is not None or (p.planned_end is not None and p.planned_end < t)
        if ended and p.test_result is None:
            users = aud.holders("phases.test", s) - {p.responsible_id}
            fire("phase_awaiting_test", str(p.id), users, "مرحلة بانتظار نتيجة الاختبار: " + s.name_ar[:150],
                 f"{p.name[:150]} – انتهت ({(p.actual_end or p.planned_end).isoformat()}) ولم تسجل نتيجة اختبارها.",
                 _link(s, "development"), "plan_phase")

    # 10: SRS drafts not updated
    for d in db.scalars(select(SrsDocument).where(SrsDocument.archived_at.is_(None), SrsDocument.status == "draft")):
        s = scen.get(d.scenario_id)
        if s is None or s.id not in live or (d.change_req_id and crs.get(d.change_req_id) and crs[d.change_req_id].status in CR_DEAD):
            continue
        last = _local(max(x for x in (d.updated_at, d.created_at) if x))
        if (t - last).days >= cfg["reminder_srs_stale_days"]:
            fire("srs_draft_stale", f"{d.id}:{last.isoformat()}", aud.only_visible({d.created_by, d.last_edit_by}, s),
                 "مسودة وثيقة متطلبات لم تحدث: " + s.name_ar[:150],
                 f"{s.reference_no} – الإصدار {d.version_no} مسودة لم تعدل منذ {last.isoformat()} ({(t - last).days} يوما).",
                 _link(s, "development"), "srs_document")

    # 12: acceptance passed, no handover (first development)
    handed = set(db.scalars(select(ScenarioHandover.scenario_id).where(
        ScenarioHandover.archived_at.is_(None), ScenarioHandover.change_req_id.is_(None))))
    acc_mtgs = list(db.scalars(select(ScenarioMeeting).where(
        ScenarioMeeting.archived_at.is_(None), ScenarioMeeting.change_req_id.is_(None),
        ScenarioMeeting.meeting_type == "acceptance_test", ScenarioMeeting.status == "closed")))
    replaced = set(db.scalars(select(ScenarioMeeting.replaces_id).where(ScenarioMeeting.replaces_id.is_not(None))))
    latest: dict = {}
    for m in acc_mtgs:
        if m.id in replaced:
            continue
        if m.scenario_id not in latest or (m.meeting_date, m.closed_at) > (latest[m.scenario_id].meeting_date, latest[m.scenario_id].closed_at):
            latest[m.scenario_id] = m
    for sid, m in latest.items():
        s = scen.get(sid)
        if s is None or s.lifecycle_stage != "acceptance" or sid in handed or m.result not in ACCEPTED:
            continue
        since = _local(m.closed_at) or m.meeting_date
        if (t - since).days >= cfg["reminder_handover_days"]:
            fire("handover_pending", str(m.id), aud.holders("development.manage", s),
                 "قبول ناجح دون تسليم: " + s.name_ar[:150],
                 f"{s.reference_no} – اعتمد اختبار القبول في {since.isoformat()} ولم يسجل التسليم بعد {(t - since).days} يوما.",
                 _link(s, "development"), "scenario_meeting")

    # 14: change requests waiting; major change missing a close condition
    last_change = dict(db.execute(select(ChangeRequestHistory.change_req_id, func.max(ChangeRequestHistory.occurred_at))
                                  .group_by(ChangeRequestHistory.change_req_id)).all())
    for c in crs.values():
        s = scen.get(c.scenario_id)
        if s is None:
            continue
        if c.status in ("proposed", "under_study"):
            since = _local(last_change.get(c.id) or c.created_at)
            if (t - since).days >= cfg["reminder_change_wait_days"]:
                if c.status == "proposed":
                    users = aud.only_visible({c.created_by}, s) | aud.holders("changes.manage", s)
                    what = "دراسة الأثر"
                else:
                    users = aud.holders("changes.approve", s)
                    what = "القرار"
                fire("change_waiting", f"{c.id}:{c.status}", users, f"طلب تعديل ينتظر {what}: " + s.name_ar[:140],
                     f"{c.request_no or ''} – منذ {since.isoformat()} ({(t - since).days} يوما).",
                     _link(s, "improvements", f"&cr={c.id}"), "change_request")
        if c.status in ("approved", "in_progress") and c.change_size == "major":
            from app.services.changes import readiness
            r = readiness(db, s, c)
            if r["phases"] and not r["untested"] and not r["failed"] and not r["ready"]:
                missing = [x for ok, x in ((r["srs_approved"], "إصدار معتمد من وثيقة المتطلبات مرتبط بالطلب"),
                                           (r["acceptance_ok"], "اجتماع اختبار قبول مغلق بنتيجة معتمدة مرتبط بالطلب")) if not ok]
                users = aud.only_visible({c.created_by, c.study_by}, s) or aud.holders("changes.manage", s)
                fire("change_close_missing", str(c.id), users, "طلب تعديل جوهري ينقصه شرط إغلاق: " + s.name_ar[:140],
                     f"{c.request_no or ''} – اختبرت كل المراحل بنجاح، وينقص للإغلاق: " + "؛ ".join(missing) + ".",
                     _link(s, "improvements", f"&cr={c.id}"), "change_request")

    # 15: in service, no usage record in the period
    in_service = [s for s in scen.values() if s.lifecycle_stage == "in_service"]
    if in_service:
        ids = [s.id for s in in_service]
        last_use = dict(db.execute(select(ScenarioUsageRecord.scenario_id, func.max(ScenarioUsageRecord.period_end))
                                   .where(ScenarioUsageRecord.scenario_id.in_(ids), ScenarioUsageRecord.archived_at.is_(None))
                                   .group_by(ScenarioUsageRecord.scenario_id)).all())
        entered = dict(db.execute(select(ScenarioStageHistory.scenario_id, func.max(ScenarioStageHistory.occurred_at))
                                  .where(ScenarioStageHistory.scenario_id.in_(ids), ScenarioStageHistory.to_stage == "in_service")
                                  .group_by(ScenarioStageHistory.scenario_id)).all())
        for s in in_service:
            anchor = last_use.get(s.id) or s.first_run_date or _local(entered.get(s.id)) or _local(s.created_at)
            if (t - anchor).days >= cfg["reminder_usage_gap_days"]:
                users = aud.holders("scenarios.edit", s) | aud.holders("scenarios.edit_admin_training", s)
                what = f"آخر فترة استخدام مسجلة تنتهي {anchor.isoformat()}" if s.id in last_use else \
                    f"لا يوجد أي سجل استخدام منذ {anchor.isoformat()}"
                fire("usage_missing", f"{s.id}:{anchor.isoformat()}", users, "سيناريو في الخدمة دون سجل استخدام: " + s.name_ar[:140],
                     f"{s.reference_no} – {what} ({(t - anchor).days} يوما).", _link(s, "usage"), "scenario")
    return n


# ------------------------------------------------------------------ event rules
def on_requirements_meeting_closed(db: Session, s: Scenario, m: ScenarioMeeting, cu: CurrentUser) -> None:
    """Requirements-approval meeting closed and an SRS draft is open in the same context: srs.approve holders."""
    if s.is_demo:
        return
    q = select(SrsDocument).where(SrsDocument.scenario_id == s.id, SrsDocument.archived_at.is_(None),
                                  SrsDocument.status == "draft")
    q = q.where(SrsDocument.change_req_id == m.change_req_id) if m.change_req_id else q.where(SrsDocument.change_req_id.is_(None))
    d = db.scalar(q.order_by(SrsDocument.version_no.desc()).limit(1))
    if d is None:
        return
    aud = Audience(db)
    _send(db, aud.holders("srs.approve", s) - {cu.id}, "srs_ready_for_approval",
          "وثيقة المتطلبات جاهزة للاعتماد: " + s.name_ar[:150],
          f"{s.reference_no} – أغلق اجتماع اعتماد المتطلبات ({m.meeting_date.isoformat()})، والمسودة رقم {d.version_no} بانتظار الاعتماد.",
          _link(s, "development"), "scenario_meeting", m.id)


def on_phase_test(db: Session, s: Scenario, p: ScenarioPlanPhase, cu: CurrentUser) -> None:
    """Failed phase test: the phase's responsible user."""
    if s.is_demo or p.test_result != "fail" or not p.responsible_id or p.responsible_id == cu.id:
        return
    aud = Audience(db)
    _send(db, aud.only_visible({p.responsible_id}, s), "phase_test_failed", "لم تنجح المرحلة في الاختبار: " + s.name_ar[:150],
          f"{p.name[:150]} – نتيجة الاختبار {p.test_date.isoformat() if p.test_date else ''}: غير ناجح. "
          + (p.test_notes or "")[:300], _link(s, "development"), "plan_phase", p.id)


def on_srs_approved(db: Session, s: Scenario, d: SrsDocument, cu: CurrentUser) -> None:
    """SRS version approved: programmers assigned to the scenario + responsible users of the context's phases."""
    if s.is_demo:
        return
    aud = Audience(db)
    q = (select(ScenarioPlanPhase.responsible_id).join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
         .where(ScenarioPlan.scenario_id == s.id, ScenarioPlan.archived_at.is_(None), ScenarioPlanPhase.archived_at.is_(None),
                ScenarioPlanPhase.responsible_id.is_not(None)))
    q = q.where(ScenarioPlan.change_req_id == d.change_req_id) if d.change_req_id else q.where(ScenarioPlan.change_req_id.is_(None))
    users = (aud.programmers(s) | aud.only_visible(set(db.scalars(q)), s)) - {cu.id}
    _send(db, users, "srs_approved", f"اعتمد الإصدار {d.version_no} من وثيقة المتطلبات: " + s.name_ar[:140],
          f"{s.reference_no} – الإصدار المعتمد هو المرجع للتنفيذ.", _link(s, "development"), "srs_document", d.id)


def on_handover(db: Session, s: Scenario, h: ScenarioHandover, cu: CurrentUser) -> None:
    """Handover recorded: registrar, request approver and the responsible users of the phases."""
    if s.is_demo:
        return
    aud = Audience(db)
    req = db.get(ScenarioRequest, s.id)
    q = (select(ScenarioPlanPhase.responsible_id).join(ScenarioPlan, ScenarioPlan.id == ScenarioPlanPhase.plan_id)
         .where(ScenarioPlan.scenario_id == s.id, ScenarioPlan.archived_at.is_(None), ScenarioPlanPhase.archived_at.is_(None)))
    q = q.where(ScenarioPlan.change_req_id == h.change_req_id) if h.change_req_id else q.where(ScenarioPlan.change_req_id.is_(None))
    if h.change_req_id:  # change-request hand-over: the request's registrar and decision maker
        cr = db.get(CR, h.change_req_id)
        ids = {cr.created_by, cr.decided_by, *db.scalars(q)}
    else:
        ids = {s.created_by, req.decided_by if req else None, *db.scalars(q)}
    _send(db, aud.only_visible(ids, s) - {cu.id}, "handover_done", "سلم السيناريو للقسم المستلم: " + s.name_ar[:150],
          f"{s.reference_no} – تاريخ التسليم {h.handover_date.isoformat()}، الإصدار {h.version_label}، المستلم {h.receiver_name[:100]}.",
          _link(s, "development"), "scenario_handover", h.id)
