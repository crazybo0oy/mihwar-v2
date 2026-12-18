"""Training needs analysis (TNA) document (release 2.1.0, owner request 2026-12-18).

- Available on design-request cards (origin = request). It sits between the request and the decision: it can be
  edited while the request is new, under study or deferred; after the decision the approved version stays as the
  basis of the SRS and the evaluation (a later edit needs a new version, still allowed while not cancelled).
- draft -> approved -> superseded, like the SRS: an approved or superseded version is IMMUTABLE for everyone.
- Fixed structure (SECTIONS). A first draft is pre-filled from the card (request + training tab + objectives).
- Approval (permission requests.approve) records the requesting entity's representative (the paper signature on
  the printed copy) and a SHA-256 of the frozen content. Separation of duties follows sod_request_approval.
- The approved TNA's objectives pre-fill the SRS "learning objectives" section (see srs.prefill).
"""
import hashlib
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.models.base import utcnow
from app.models.lifecycle import ScenarioRequest
from app.models.scenario import Scenario, ScenarioAdministrative, ScenarioSkill, ScenarioTraining
from app.models.tna import TnaDocument, TnaSection
from app.security.deps import CurrentUser
from app.services import audit
from app.services.lifecycle import _lock, sod_mode

EDIT_PERM, APPROVE_PERM = "requests.study", "requests.approve"
CLOSED_STAGES = ("rejected", "cancelled")
# code, Arabic title, default guidance text
# 2.1.0 (owner's structure, 2026-12-18): his 12 elements + objectives (with success indicators) + recommendation
SECTIONS = (
    ("problem", "المشكلة", "ما المشكلة التي نريد معالجتها؟"),
    ("current_performance", "الأداء الحالي", "كيف يؤدي الموظف المهمة حاليا؟"),
    ("required_performance", "الأداء المطلوب", "كيف يفترض أن يؤدي الموظف المهمة؟"),
    ("performance_gap", "فجوة الأداء", "ما الفرق بين الأداء الحالي والمطلوب؟"),
    ("gap_causes", "أسباب الفجوة", "لماذا يوجد قصور في الأداء؟"),
    ("evidence", "الأدلة", "ما البيانات التي تثبت وجود المشكلة؟"),
    ("target_group", "الفئة المستهدفة", "من يحتاج إلى التدريب؟"),
    ("knowledge", "المعارف", "ماذا يجب أن يعرف المتدرب؟"),
    ("skills", "المهارات", "ماذا يجب أن يتقن المتدرب؟"),
    ("behaviors", "السلوكيات", "ما السلوك المطلوب تطويره؟"),
    ("current_training", "التدريب الحالي", "كيف يتم التدريب على المهمة حاليا؟"),
    ("vr_fit", "ملاءمة الواقع الافتراضي", "لماذا نحتاج إلى التدريب الافتراضي تحديدا؟"),
    ("objectives", "الأهداف التدريبية ومؤشرات النجاح", "ما الذي يجب أن يتقنه المتدرب بعد التدريب؟ هدف في كل سطر، وبجانبه مؤشر نجاحه."),
    ("recommendation", "التوصية", "هل الحل تدريبي أم غير تدريبي؟ وما التوصية النهائية ومبررها؟"),
)
# codes of the first 2.1.0 structure whose text carries over into a new version
OLD_CODES = {"problem": "background", "vr_fit": "why_vr", "skills": "tasks_skills"}
TITLES = {c: t for c, t, _ in SECTIONS}


def _invalid(msg: str, code: str = "invalid") -> AppError:
    return AppError(msg, code=code, status_code=422)


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def _need(cu: CurrentUser, perm: str) -> None:
    if not cu.has(perm):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")


def available(s: Scenario) -> bool:
    return s.origin == "request"


def _live(db: Session, s: Scenario) -> None:
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    if not available(s):
        raise Conflict("وثيقة الاحتياج التدريبي متاحة لطلبات التصميم.", code="not_a_request")
    if _lock(db, s) in CLOSED_STAGES:
        raise Conflict("الطلب مرفوض أو ملغى، فلا تعدل وثيقة الاحتياج التدريبي.", code="invalid_stage")


def _check_version(current: int, sent: int) -> None:
    if current != sent:
        raise Conflict("تم تعديل هذا السجل من مستخدم آخر. يرجى التحديث وإعادة المحاولة.", code="version_conflict")


# ------------------------------------------------------------------ queries
def docs(db: Session, s: Scenario) -> list[TnaDocument]:
    return list(db.scalars(select(TnaDocument).where(TnaDocument.scenario_id == s.id, TnaDocument.archived_at.is_(None))
                           .order_by(TnaDocument.version_no.desc())))


def get_doc(db: Session, s: Scenario, tid) -> TnaDocument:
    d = db.get(TnaDocument, tid)
    if d is None or d.scenario_id != s.id or d.archived_at is not None:
        raise NotFound("إصدار وثيقة الاحتياج التدريبي غير موجود.")
    return d


def approved_doc(db: Session, s: Scenario) -> TnaDocument | None:
    return db.scalar(select(TnaDocument).where(TnaDocument.scenario_id == s.id, TnaDocument.archived_at.is_(None),
                                               TnaDocument.status == "approved").limit(1))


def sections_of(db: Session, d: TnaDocument) -> list[TnaSection]:
    return list(db.scalars(select(TnaSection).where(TnaSection.tna_id == d.id, TnaSection.archived_at.is_(None))
                           .order_by(TnaSection.sort_order)))


def approved_objectives(db: Session, s: Scenario) -> str | None:
    d = approved_doc(db, s)
    if d is None:
        return None
    return next(((x.body or "").strip() or None for x in sections_of(db, d) if x.section_code == "objectives"), None)


def status_of(db: Session, s: Scenario) -> dict:
    """Short status for the card's next-step panel, the review screen and the decision."""
    if not available(s):
        return {"available": False}
    rows = docs(db, s)
    cur = next((d for d in rows if d.status == "draft"), None) or (rows[0] if rows else None)
    filled = sum(1 for x in sections_of(db, cur) if (x.body or "").strip() and x.body.strip() not in DEFAULTS) if cur else 0
    return {"available": True, "exists": cur is not None, "status": cur.status if cur else None,
            "version_no": cur.version_no if cur else None, "filled": filled, "total": len(SECTIONS),
            "approved": any(d.status == "approved" for d in rows)}


DEFAULTS = {g for _, _, g in SECTIONS}


# ------------------------------------------------------------------ prefill
def _ref_name(db: Session, rid):
    from app.services.srs import _ref_name as rn
    return rn(db, rid)


def prefill(db: Session, s: Scenario, code: str) -> str | None:
    req = db.get(ScenarioRequest, s.id)
    tr = db.get(ScenarioTraining, s.id)
    j = lambda *xs: "\n".join(x for x in xs if x) or None  # noqa: E731
    if code == "problem":
        return j(req.idea_summary if req else None, tr.problem_addressed if tr else None)
    if code == "current_performance":
        return tr.current_performance if tr else None
    if code == "required_performance":
        return tr.required_performance if tr else None
    if code == "target_group":
        adm = db.get(ScenarioAdministrative, s.id)
        return j(f"الفئة المستهدفة: {_ref_name(db, tr.target_group_id)}" if tr and tr.target_group_id else None,
                 f"المستوى الوظيفي: {tr.target_job_level}" if tr and tr.target_job_level else None,
                 f"عدد المتدربين في الجلسة: {tr.trainees_per_session}" if tr and tr.trainees_per_session else None,
                 f"الجهة الطالبة: {_ref_name(db, adm.requesting_entity_id)}" if adm and adm.requesting_entity_id else None)
    if code == "knowledge":
        return tr.knowledge_targeted if tr else None
    if code == "skills":
        skills = [k.skill_text or _ref_name(db, k.skill_id) for k in db.scalars(
            select(ScenarioSkill).where(ScenarioSkill.scenario_id == s.id))]
        return j(*(f"- {k}" for k in skills if k))
    if code == "behaviors":
        return tr.behaviors_targeted if tr else None
    if code == "current_training":
        return j(f"البرنامج: {tr.training_program}" if tr and tr.training_program else None,
                 f"نوع الدورة: {tr.course_type}" if tr and tr.course_type else None,
                 f"طريقة التنفيذ: {tr.delivery_method}" if tr and tr.delivery_method else None)
    if code == "objectives":
        from app.services.srs import _objectives
        return _objectives(db, s)
    return None


# ------------------------------------------------------------------ actions
def create_version(db: Session, s: Scenario, data, cu: CurrentUser, ip) -> TnaDocument:
    _need(cu, EDIT_PERM)
    _live(db, s)
    rows = docs(db, s)
    if any(d.status == "draft" for d in rows):
        raise Conflict("توجد مسودة مفتوحة لوثيقة الاحتياج التدريبي. عدلها بدلا من إنشاء إصدار جديد.", code="draft_exists")
    prev = rows[0] if rows else None
    no = (db.scalar(select(func.max(TnaDocument.version_no)).where(TnaDocument.scenario_id == s.id)) or 0) + 1
    d = TnaDocument(scenario_id=s.id, version_no=no, status="draft", based_on_id=prev.id if prev else None,
                    change_summary=data.change_summary, last_edit_by=cu.id, created_by=cu.id, updated_by=cu.id)
    db.add(d)
    db.flush()
    old = {x.section_code: x.body for x in sections_of(db, prev)} if prev else {}
    for i, (code, title, guide) in enumerate(SECTIONS, 1):
        body = old.get(code) or old.get(OLD_CODES.get(code, "")) if prev else None
        body = body or prefill(db, s, code) or guide
        db.add(TnaSection(tna_id=d.id, section_code=code, title=title, body=body, sort_order=i * 10,
                          created_by=cu.id, updated_by=cu.id))
    db.flush()
    audit.record(db, "tna_create", user=cu.user, ip=ip, entity_type="tna_document", entity_id=d.id,
                 entity_label=_label(s), changes={"version_no": no, "based_on": prev.version_no if prev else None})
    db.commit()
    return d


def update_version(db: Session, s: Scenario, tid, data, cu: CurrentUser, ip) -> None:
    _need(cu, EDIT_PERM)
    d = get_doc(db, s, tid)
    _live(db, s)
    if d.status != "draft":
        raise Conflict("هذا الإصدار معتمد ومقفل ولا يعدل. أنشئ إصدارا جديدا للتعديل.", code="tna_locked")
    _check_version(d.version, data.version)
    secs = {x.section_code: x for x in sections_of(db, d)}
    changed = []
    for item in data.sections:
        sec = secs.get(item.section_code)
        if sec is None:
            raise _invalid("قسم غير موجود في هذا الإصدار من الوثيقة.", "invalid_section")
        if (sec.body or None) != (item.body or None):
            sec.body, sec.updated_by = item.body, cu.id
            changed.append(sec.section_code)
    summary_changed = (d.change_summary or None) != (data.change_summary or None)
    d.change_summary = data.change_summary
    d.last_edit_by, d.updated_by, d.updated_at = cu.id, cu.id, utcnow()
    db.flush()
    if changed or summary_changed:
        audit.record(db, "tna_update", user=cu.user, ip=ip, entity_type="tna_document", entity_id=d.id,
                     entity_label=_label(s), changes={"version_no": d.version_no, "sections": changed})
    db.commit()


def _hash(secs: list[TnaSection]) -> str:
    blob = [[x.section_code, x.title, x.body or ""] for x in secs]
    return hashlib.sha256(json.dumps(blob, ensure_ascii=False).encode("utf-8")).hexdigest()


def approve(db: Session, s: Scenario, tid, data, cu: CurrentUser, ip) -> None:
    _need(cu, APPROVE_PERM)
    d = get_doc(db, s, tid)
    _live(db, s)
    if d.status != "draft":
        raise Conflict("هذا الإصدار معتمد ومقفل.", code="tna_locked")
    _check_version(d.version, data.version)
    secs = sections_of(db, d)
    # 2.1.0 (personal use): empty sections and the entity representative are warnings in the UI, never blockers
    rep = (data.entity_approver or "").strip() or None
    mode = sod_mode(db)
    self_ = cu.id in {d.created_by, d.last_edit_by} - {None}
    sar = (data.self_approval_reason or "").strip() or None
    if self_ and mode == "enforce":
        raise Forbidden("فصل المهام مفعل: لا يجوز لمن أنشأ الوثيقة أو عدلها أن يعتمدها.", code="sod_enforced")
    if self_ and mode == "warn" and (not sar or len(sar) < 5):
        raise Conflict("أنت من أنشأ هذا الإصدار أو عدله آخر مرة. اكتب سند الاعتماد الذاتي للمتابعة.",
                       code="self_approval_reason_required")
    for prev in db.scalars(select(TnaDocument).where(TnaDocument.scenario_id == s.id, TnaDocument.status == "approved")):
        prev.status, prev.updated_by = "superseded", cu.id
    d.status, d.approved_at, d.approved_by, d.updated_by = "approved", utcnow(), cu.id, cu.id
    d.entity_approver = rep
    d.self_approved, d.self_appr_reason, d.sod_mode = self_, sar if self_ else None, mode
    d.content_sha256 = _hash(secs)
    db.flush()
    audit.record(db, "tna_approve", user=cu.user, ip=ip, entity_type="tna_document", entity_id=d.id,
                 entity_label=_label(s), changes={"version_no": d.version_no, "entity_approver": rep,
                                                  "content_sha256": d.content_sha256, "self_approved": self_,
                                                  "sod_mode": mode})
    db.commit()


# ------------------------------------------------------------------ output
def _iso(v):
    return v.isoformat() if v is not None else None


def _doc_out(d: TnaDocument, names: dict) -> dict:
    return {"id": str(d.id), "version": d.version, "version_no": d.version_no, "status": d.status,
            "change_summary": d.change_summary, "created_at": _iso(d.created_at),
            "created_by": str(d.created_by) if d.created_by else None,
            "last_edit_by": str(d.last_edit_by) if d.last_edit_by else None,
            "created_by_name": names.get(d.created_by), "last_edit_by_name": names.get(d.last_edit_by),
            "updated_at": _iso(d.updated_at), "approved_at": _iso(d.approved_at),
            "approved_by_name": names.get(d.approved_by), "entity_approver": d.entity_approver,
            "content_sha256": d.content_sha256, "self_approved": d.self_approved,
            "self_approval_reason": d.self_appr_reason}


def payload(db: Session, s: Scenario, cu: CurrentUser) -> dict:
    from app.services.srs import _names
    ok = available(s)
    rows = docs(db, s) if ok else []
    live = ok and s.archived_at is None and s.lifecycle_stage not in CLOSED_STAGES
    has_draft = any(d.status == "draft" for d in rows)
    names = _names(db, {x for d in rows for x in (d.created_by, d.last_edit_by, d.approved_by)})
    return {"available": ok, "stage": s.lifecycle_stage, "me": str(cu.id), "sod": {"mode": sod_mode(db)},
            "can": {"create": live and cu.has(EDIT_PERM) and not has_draft, "edit": live and cu.has(EDIT_PERM),
                    "approve": live and cu.has(APPROVE_PERM), "export": cu.has("documents.view")},
            "versions": [_doc_out(d, names) for d in rows], "status": status_of(db, s)}


def detail(db: Session, s: Scenario, d: TnaDocument) -> dict:
    from app.services.srs import _card_info, _names, _template_info
    names = _names(db, {d.created_by, d.last_edit_by, d.approved_by})
    hist = [x for x in docs(db, s) if x.version_no <= d.version_no]
    return {**_doc_out(d, names),
            "scenario": {"id": str(s.id), "reference_no": s.reference_no, "name_ar": s.name_ar, "name_en": s.name_en},
            "sections": [{"section_code": x.section_code, "title": x.title, "body": x.body, "sort_order": x.sort_order,
                          "is_default": (x.body or "").strip() in DEFAULTS} for x in sections_of(db, d)],
            "history": [{"version_no": x.version_no, "status": x.status, "created_at": _iso(x.created_at),
                         "approved_at": _iso(x.approved_at), "change_summary": x.change_summary}
                        for x in sorted(hist, key=lambda r: r.version_no)],
            "card": _card_info(db, s), "template": _template_info(db, s)}


def log_output(db: Session, s: Scenario, d: TnaDocument, kind: str, cu: CurrentUser, ip) -> None:
    audit.record(db, "tna_export", user=cu.user, ip=ip, entity_type="tna_document", entity_id=d.id,
                 entity_label=_label(s), changes={"version_no": d.version_no, "status": d.status, "format": kind})
    db.commit()
