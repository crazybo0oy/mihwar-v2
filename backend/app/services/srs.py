"""Requirements document (SRS) with versions + storyboard (2.0.0 batch 3 = process 2, steps 2-3).

Owner decisions and security review (section 5, A1-A4, A8):
- The SRS lives in the scenario card (request cards from "approved for execution" on), one row per version.
- draft -> approved -> superseded. An approved or superseded version is IMMUTABLE: every edit is refused, even
  for an administrator. Any edit after approval = a new draft version (copied from the latest one). Editing the
  storyboard after approval creates that new draft automatically.
- The SRS lock is independent from the card's data_status (re-opening the card does not unlock it), and SRS /
  storyboard records are process records: the approved-card lock does not block them.
- Approval requires a CLOSED requirements-approval meeting of the same card with signed minutes that is not
  replaced by a correction record and not already used by another version. The approval stores the meeting id,
  the minutes' SHA-256, the entity representative, and a SHA-256 of the frozen content (sections + scenes with
  each image's SHA-256). The storyboard (scenario_scenes) is copied into srs_scenes.
- Separation of duties (same setting as request approval, sod_request_approval): "self" = the approver created
  the version or edited it last. off: flagged only; warn (default): a written reason is required and the
  approval is flagged self_approved; enforce: refused.
- Section structure = the active options of the reference list `srs_section` (configurable by the admin).
- Files used by the storyboard or by an approved version cannot be archived (A1).
"""
import hashlib
import json

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.models.base import utcnow
from app.models.development import ScenarioMeeting
from app.models.lifecycle import ScenarioRequest
from app.models.identity import User
from app.models.organization import ReferenceData
from app.models.scenario import (
    Attachment, Scenario, ScenarioAdministrative, ScenarioDesign, ScenarioDevice, ScenarioObjective, ScenarioScene,
    ScenarioTechnical, ScenarioTraining,
)
from app.models.srs import SrsDocument, SrsScene, SrsSection
from app.security.deps import CurrentUser
from app.services import audit
from app.services.attachments import IMAGE_EXT
from app.services.development import MEETING_STAGES, _replaced_ids
from app.services.lifecycle import _lock, sod_mode
from app.services.srs_template import SOURCE, chapter_of, doc_settings

SRS_STAGES = MEETING_STAGES  # approved_for_execution, in_development, acceptance, in_service
SCENE_FIELDS = ("title", "description", "interactions", "decision_points", "feedback", "notes", "image_att_id")
PREFILLED = ("introduction", "stakeholders", "objectives", "scenario_flow", "technical", "purpose", "learning_objectives",
             "scenario_description", "scenario_steps", "operation_modes", "interfaces_performance")


def _invalid(msg: str, code: str = "invalid") -> AppError:
    return AppError(msg, code=code, status_code=422)


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def _need(cu: CurrentUser, perm: str) -> None:
    if not cu.has(perm):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")


def available(s: Scenario) -> bool:
    # 2.1.0: existing (inventory) scenarios can have an SRS too (Bu documents the 30 imported scenarios).
    return s.origin == "inventory" or (s.origin == "request" and s.lifecycle_stage in SRS_STAGES)


def can_upload_storyboard(cu: CurrentUser, s: Scenario) -> bool:
    if s.archived_at is not None or not (cu.has("documents.upload") and cu.has("srs.edit")):
        return False
    return available(s) or _major_change_open(s)


def _major_change_open(s: Scenario) -> bool:
    from sqlalchemy.orm import object_session

    from app.models.evaluation import ImprovementOpportunity as CR
    db = object_session(s)
    return db is not None and bool(db.scalar(select(CR.id).where(
        CR.scenario_id == s.id, CR.archived_at.is_(None), CR.change_size == "major",
        CR.status.in_(("approved", "in_progress"))).limit(1)))


def _cr(db: Session, s: Scenario, cr_id):
    if not cr_id:
        return None
    from app.services.changes import get_cr
    return get_cr(db, s, cr_id)


def _ctx(col, cr_id):
    return col == cr_id if cr_id else col.is_(None)


def _live(db: Session, s: Scenario, cr=None) -> str:
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    if cr is not None:  # 2.0.0-b4: SRS of a major change request (in-service or inventory card)
        from app.services.changes import ensure_linkable
        _lock(db, s)
        ensure_linkable(db, s, cr, "srs")
        return "change"
    if s.origin == "inventory":  # 2.1.0: an existing scenario documents its SRS at any time
        return _lock(db, s) or "in_service"
    if s.origin != "request":
        raise Conflict("وثيقة المتطلبات متاحة لطلبات التصميم في هذه الدفعة.", code="not_a_request")
    stage = _lock(db, s)
    if stage not in SRS_STAGES:
        raise Conflict("وثيقة المتطلبات تتاح بعد اعتماد الطلب للتنفيذ.", code="invalid_stage")
    return stage


def _check_version(current: int, sent: int) -> None:
    if current != sent:
        raise Conflict("تم تعديل هذا السجل من مستخدم آخر. يرجى التحديث وإعادة المحاولة.", code="version_conflict")


# ------------------------------------------------------------------ queries
def _docs(db: Session, s: Scenario, cr_id=None) -> list[SrsDocument]:
    return list(db.scalars(select(SrsDocument).where(
        SrsDocument.scenario_id == s.id, SrsDocument.archived_at.is_(None), _ctx(SrsDocument.change_req_id, cr_id))
        .order_by(SrsDocument.version_no.desc())))


def get_doc(db: Session, s: Scenario, sid) -> SrsDocument:
    d = db.get(SrsDocument, sid)
    if d is None or d.scenario_id != s.id or d.archived_at is not None:
        raise NotFound("إصدار وثيقة المتطلبات غير موجود.")
    return d


def approved_doc(db: Session, s: Scenario) -> SrsDocument | None:
    """The scenario's current approved SRS (initial development or a later major change request)."""
    return db.scalar(select(SrsDocument).where(
        SrsDocument.scenario_id == s.id, SrsDocument.archived_at.is_(None), SrsDocument.status == "approved")
        .order_by(SrsDocument.version_no.desc()).limit(1))


def sections_of(db: Session, d: SrsDocument) -> list[SrsSection]:
    return list(db.scalars(select(SrsSection).where(SrsSection.srs_id == d.id, SrsSection.archived_at.is_(None))
                           .order_by(SrsSection.sort_order, SrsSection.section_code)))


def snapshot_scenes(db: Session, d: SrsDocument) -> list[SrsScene]:
    return list(db.scalars(select(SrsScene).where(SrsScene.srs_id == d.id).order_by(SrsScene.sort_order)))


def live_scenes(db: Session, s: Scenario) -> list[ScenarioScene]:
    return list(db.scalars(select(ScenarioScene).where(ScenarioScene.scenario_id == s.id)
                           .order_by(ScenarioScene.sort_order, ScenarioScene.created_at)))


def section_defs(db: Session) -> list[ReferenceData]:
    return list(db.scalars(select(ReferenceData).where(
        ReferenceData.category == "srs_section", ReferenceData.is_active.is_(True), ReferenceData.archived_at.is_(None))
        .order_by(ReferenceData.sort_order, ReferenceData.name_ar)))


# ------------------------------------------------------------------ pre-fill from the card (first draft only)
def _ref_name(db: Session, rid) -> str | None:
    return db.scalar(select(ReferenceData.name_ar).where(ReferenceData.id == rid)) if rid else None


def _lines(pairs) -> str | None:
    out = [f"{k}: {v}" for k, v in pairs if v not in (None, "")]
    return "\n".join(out) or None


def _objectives(db: Session, s: Scenario) -> str | None:
    objs = db.scalars(select(ScenarioObjective).where(ScenarioObjective.scenario_id == s.id)
                      .order_by(ScenarioObjective.sort_order))
    return "\n".join(f"{i}. {o.objective_text}" for i, o in enumerate(objs, 1)) or None


def _devices(db: Session, s: Scenario) -> list[str]:
    return [x for x in (d.device_text or _ref_name(db, d.device_id) for d in db.scalars(
        select(ScenarioDevice).where(ScenarioDevice.scenario_id == s.id).order_by(ScenarioDevice.sort_order))) if x]


def _yes_no(v, en: bool):
    return None if v is None else (("Yes" if v else "No") if en else ("نعم" if v else "لا"))


def prefill(db: Session, s: Scenario, code: str, lang: str = "ar") -> str | None:
    """Text taken from the card for a new draft (None = nothing on the card: the section's default text applies).
    2.1.0 template codes use English labels when the document language is English."""
    en = lang == "en"
    L = (lambda e, a: e) if en else (lambda e, a: a)  # noqa: E731
    if code in ("introduction", "scenario_description"):
        return s.description or None
    if code == "purpose":
        tr = db.get(ScenarioTraining, s.id)
        return "\n".join(x for x in ((tr.training_need, tr.problem_addressed) if tr else ()) if x) or None
    if code in ("objectives", "learning_objectives"):  # 2.1.0: the approved TNA's objectives come first
        from app.services.tna import approved_objectives
        return approved_objectives(db, s) or _objectives(db, s)
    if code in ("scenario_flow", "scenario_steps"):
        return "\n".join(f"{i}. {sc.title}" for i, sc in enumerate(live_scenes(db, s), 1)) or None
    if code == "stakeholders":
        adm = db.get(ScenarioAdministrative, s.id)
        tr = db.get(ScenarioTraining, s.id)
        rows = [(L("Client Department", "الجهة الطالبة"), _ref_name(db, adm.requesting_entity_id) if adm else None),
                (L("Beneficiary", "الجهة المستفيدة"), _ref_name(db, adm.beneficiary_entity_id) if adm else None),
                (L("Target Group", "الفئة المستهدفة"), _ref_name(db, tr.target_group_id) if tr else None),
                (L("Target Job Level", "المستوى الوظيفي المستهدف"), tr.target_job_level if tr else None)]
        if code == "stakeholders" and adm is not None:
            rows += [(L("Project Design & Development", "التصميم والتطوير"), adm.developer_entity),
                     (L("Project Manager", "مدير المشروع"), adm.project_manager),
                     (L("Development Team", "فريق التطوير"), adm.team_members),
                     (L("Responsible Programmer", "المبرمج المسؤول"), adm.responsible_programmer),
                     (L("Subject Matter Expert", "خبير المحتوى"), adm.subject_expert)]
        return _lines(rows)
    if code == "operation_modes":
        t = db.get(ScenarioTechnical, s.id)
        tr = db.get(ScenarioTraining, s.id)
        multi = t.multi_user if t else None
        return _lines([
            (L("Players", "عدد المستخدمين"), None if multi is None else (
                L("Multi-user", "متعدد المستخدمين") if multi else L("Single user", "مستخدم واحد"))),
            (L("Trainees per session", "عدد المتدربين في الجلسة"), tr.trainees_per_session if tr else None),
            (L("Session duration (hours)", "مدة الجلسة (ساعة)"), tr.duration_hours if tr else None),
            (L("Delivery method", "طريقة التنفيذ"), tr.delivery_method if tr else None),
            (L("Trainer role", "دور المدرب"), tr.trainer_role if tr else None),
            (L("Network required", "يحتاج شبكة"), _yes_no(t.needs_network, en) if t else None)])
    if code in ("technical", "interfaces_performance"):
        t = db.get(ScenarioTechnical, s.id)
        devices = _devices(db, s)
        req = db.get(ScenarioRequest, s.id) if code == "technical" else None  # 2.1.0: technical opinion
        if t is None and not devices and not (req and (req.tech_requirements or req.tech_tools or req.tech_approach)):
            return None
        opinion = ((L("Technical requirements", "المتطلبات الفنية"), req.tech_requirements),
                   (L("Software & tools", "البرامج والأدوات"), req.tech_tools),
                   (L("Build approach", "طريقة البناء"), req.tech_approach)) if req else ()
        return _lines([*opinion,
                       (L("Technology", "التقنية"), _ref_name(db, t.technology_id) if t else None),
                       (L("Development engine", "محرك التطوير"), _ref_name(db, t.engine_id) if t else None),
                       (L("User interface / headset", "نوع النظارة"), t.headset_type if t else None),
                       (L("Hardware interface", "الأجهزة المطلوبة"), t.required_devices if t else None),
                       (L("Devices", "الأجهزة"), "، ".join(devices) or None),
                       (L("Operating system", "أنظمة التشغيل"), t.supported_os if t else None),
                       (L("Minimum requirements", "الحد الأدنى للمواصفات"), t.min_specs if t else None),
                       (L("Recommended requirements", "المواصفات الموصى بها"), t.recommended_specs if t else None)])
    return None


# ------------------------------------------------------------------ versions
def _new_version(db: Session, s: Scenario, cu: CurrentUser, ip, summary: str | None, auto: bool,
                 cr=None, language: str | None = None) -> SrsDocument:
    docs = _docs(db, s, cr.id if cr else None)
    if any(d.status == "draft" for d in docs):
        raise Conflict("توجد مسودة مفتوحة لوثيقة المتطلبات. عدلها بدلا من إنشاء إصدار جديد.", code="draft_exists")
    prev = docs[0] if docs else None
    if prev is None and cr is not None:  # a change request's first SRS starts from the current approved one
        prev = approved_doc(db, s)
    no = (db.scalar(select(func.max(SrsDocument.version_no)).where(SrsDocument.scenario_id == s.id)) or 0) + 1
    lang = language or (prev.language if prev is not None else None) or doc_settings(db)["srs_language"]
    d = SrsDocument(scenario_id=s.id, version_no=no, status="draft", based_on_id=prev.id if prev else None, language=lang,
                    change_req_id=cr.id if cr else None, change_summary=summary, last_edit_by=cu.id, created_by=cu.id, updated_by=cu.id)
    db.add(d)
    db.flush()
    have: set[str] = set()
    order = 0
    if prev is not None:
        for sec in sections_of(db, prev):
            db.add(SrsSection(srs_id=d.id, section_code=sec.section_code, title=sec.title, title_en=sec.title_en,
                              body=sec.body, sort_order=sec.sort_order, created_by=cu.id, updated_by=cu.id))
            have.add(sec.section_code)
            order = max(order, sec.sort_order)
    for ref in section_defs(db):  # first draft: the configured structure; later drafts: new sections appended
        if ref.code in have:
            continue
        order = ref.sort_order if prev is None else order + 10
        db.add(SrsSection(srs_id=d.id, section_code=ref.code, title=ref.name_ar, title_en=ref.name_en,
                          body=(prefill(db, s, ref.code, lang) or ref.description) if prev is None else ref.description,
                          sort_order=order,
                          created_by=cu.id, updated_by=cu.id))
    db.flush()
    audit.record(db, "srs_create", user=cu.user, ip=ip, entity_type="srs_document", entity_id=d.id,
                 entity_label=_label(s), changes={"version_no": no, "based_on": prev.version_no if prev else None,
                                                  **({"change_req": cr.request_no} if cr else {}),
                                                  **({"automatic": True} if auto else {}),
                                                  **({"change_summary": summary} if summary else {})})
    return d


def create_version(db: Session, s: Scenario, data, cu: CurrentUser, ip, cr_id=None) -> SrsDocument:
    _need(cu, "srs.edit")
    cr = _cr(db, s, cr_id)
    _live(db, s, cr)
    d = _new_version(db, s, cu, ip, data.change_summary, auto=False, cr=cr, language=data.language)
    db.commit()
    return d


def _ensure_draft(db: Session, s: Scenario, d: SrsDocument) -> None:
    if d.status != "draft":
        raise Conflict("هذا الإصدار من وثيقة المتطلبات معتمد ومقفل ولا يعدل. أنشئ إصدارا جديدا للتعديل.",
                       code="srs_locked")


def update_version(db: Session, s: Scenario, sid, data, cu: CurrentUser, ip) -> None:
    _need(cu, "srs.edit")
    d = get_doc(db, s, sid)
    _live(db, s, _cr(db, s, d.change_req_id))
    _ensure_draft(db, s, d)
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
    if changed or summary_changed:  # section codes only, never the content (security review section 4)
        audit.record(db, "srs_update", user=cu.user, ip=ip, entity_type="srs_document", entity_id=d.id,
                     entity_label=_label(s), changes={"version_no": d.version_no, "sections": changed,
                                                      **({"change_summary": True} if summary_changed else {})})
    db.commit()


def eligible_meetings(db: Session, s: Scenario, cr_id=None) -> list[ScenarioMeeting]:
    """Closed requirements-approval meetings with signed minutes, not replaced, not used by another version."""
    replaced = _replaced_ids(db, s)
    used = set(db.scalars(select(SrsDocument.approval_mtg_id).where(SrsDocument.scenario_id == s.id,
                                                                    SrsDocument.approval_mtg_id.is_not(None))))
    rows = db.scalars(select(ScenarioMeeting).where(
        ScenarioMeeting.scenario_id == s.id, ScenarioMeeting.archived_at.is_(None),
        ScenarioMeeting.meeting_type == "requirements_approval", ScenarioMeeting.status == "closed",
        _ctx(ScenarioMeeting.change_req_id, cr_id),
        ScenarioMeeting.minutes_att_id.is_not(None)).order_by(ScenarioMeeting.meeting_date.desc()))
    return [m for m in rows if m.id not in replaced and m.id not in used]


def _content_hash(sections: list[SrsSection], scenes: list[SrsScene]) -> str:
    blob = {"sections": [[x.section_code, x.title, x.body or ""] for x in sections],
            "scenes": [[sc.sort_order, *[str(getattr(sc, f) or "") for f in SCENE_FIELDS if f != "image_att_id"],
                        sc.image_sha256 or ""] for sc in scenes]}
    return hashlib.sha256(json.dumps(blob, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def unapprove(db: Session, s: Scenario, sid, version: int, cu: CurrentUser, ip) -> None:
    """2.1.0: revoke the approval of the current SRS version: it becomes a draft again (logged) and the version it
    had superseded becomes the approved one again. Not when a newer draft already exists."""
    _need(cu, "srs.approve")
    d = get_doc(db, s, sid)
    _live(db, s, _cr(db, s, d.change_req_id))
    if d.status != "approved":
        raise Conflict("هذا الإصدار غير معتمد.", code="srs_not_approved")
    _check_version(d.version, version)
    others = list(db.scalars(select(SrsDocument).where(SrsDocument.scenario_id == s.id, SrsDocument.id != d.id,
                                                       SrsDocument.archived_at.is_(None),
                                                       _ctx(SrsDocument.change_req_id, d.change_req_id))))
    if any(o.status == "draft" for o in others):
        raise Conflict("توجد مسودة أحدث لهذه الوثيقة. احذفها أولا ثم ألغ الاعتماد.", code="srs_newer_draft")
    for sc in snapshot_scenes(db, d):
        db.delete(sc)
    prev = max((o for o in others if o.status == "superseded"), key=lambda o: o.version_no, default=None)
    if prev is not None:
        prev.status, prev.updated_by = "approved", cu.id
    d.status, d.approved_at, d.approved_by, d.updated_by = "draft", None, None, cu.id
    d.approval_mtg_id = d.minutes_att_id = d.minutes_sha256 = d.content_sha256 = None
    d.self_approved, d.self_appr_reason = False, None
    audit.record(db, "srs_unapprove", user=cu.user, ip=ip, entity_type="srs_document", entity_id=d.id,
                 entity_label=_label(s), changes={"version_no": d.version_no})
    db.commit()


def approve(db: Session, s: Scenario, sid, data, cu: CurrentUser, ip) -> None:
    _need(cu, "srs.approve")
    d = get_doc(db, s, sid)
    _live(db, s, _cr(db, s, d.change_req_id))
    _ensure_draft(db, s, d)
    _check_version(d.version, data.version)
    m = db.get(ScenarioMeeting, data.meeting_id) if data.meeting_id else None
    if data.meeting_id and (m is None or m.scenario_id != s.id or m.archived_at is not None):
        raise _invalid("الاجتماع المختار غير موجود في هذا السيناريو.", "invalid_meeting")
    if m is not None and m.id not in {x.id for x in eligible_meetings(db, s, d.change_req_id)}:
        raise Conflict("اعتماد الوثيقة يتطلب اجتماع اعتماد متطلبات مغلقا بمحضر موقع، غير مصحح بسجل بديل، ولم يستخدم لاعتماد إصدار آخر.",  # noqa: E501
                       code="meeting_required")
    secs = sections_of(db, d)
    if not any((x.body or "").strip() for x in secs):
        raise _invalid("الوثيقة فارغة. اكتب محتوى الأقسام قبل الاعتماد.", "srs_empty")

    mode = sod_mode(db)
    self_ = cu.id in {d.created_by, d.last_edit_by} - {None}
    sar = (data.self_approval_reason or "").strip() or None
    if self_ and mode == "enforce":
        raise Forbidden("فصل المهام مفعل: لا يجوز لمن أنشأ إصدار الوثيقة أو عدله أن يعتمده.", code="sod_enforced")
    if self_ and mode == "warn" and (not sar or len(sar) < 5):
        raise Conflict("أنت من أنشأ هذا الإصدار أو عدله آخر مرة. اكتب سند الاعتماد الذاتي للمتابعة.",
                       code="self_approval_reason_required")

    # freeze the storyboard (A1: the image's SHA-256 is kept with the snapshot)
    scenes = []
    for sc in live_scenes(db, s):
        img = db.get(Attachment, sc.image_att_id) if sc.image_att_id else None
        snap = SrsScene(srs_id=d.id, source_scene_id=sc.id, sort_order=sc.sort_order,
                        image_sha256=img.sha256 if img else None, created_by=cu.id, updated_by=cu.id,
                        **{f: getattr(sc, f) for f in SCENE_FIELDS})
        db.add(snap)
        scenes.append(snap)
    for prev in db.scalars(select(SrsDocument).where(SrsDocument.scenario_id == s.id, SrsDocument.status == "approved")):
        prev.status, prev.updated_by = "superseded", cu.id
    rep = (" – ".join(x for x in (m.entity_rep_name, m.entity_rep_role) if x) if m else None) \
        or (data.entity_approver or "").strip() or None
    d.status, d.approved_at, d.approved_by, d.updated_by = "approved", utcnow(), cu.id, cu.id
    if m is not None:
        d.approval_mtg_id, d.minutes_att_id, d.minutes_sha256 = m.id, m.minutes_att_id, m.minutes_sha256
    d.entity_approver = rep
    d.self_approved, d.self_appr_reason, d.sod_mode = self_, sar if self_ else None, mode
    d.content_sha256 = _content_hash(secs, scenes)
    db.flush()
    if scenes:  # the design tab's "storyboard exists" becomes yes (auto-derived, no tab version bump)
        _set_has_storyboard(db, s, cu)
    audit.record(db, "srs_approve", user=cu.user, ip=ip, entity_type="srs_document", entity_id=d.id,
                 entity_label=_label(s), changes={
                     "version_no": d.version_no, "meeting_id": str(m.id) if m else None, "minutes_sha256": d.minutes_sha256,
                     "content_sha256": d.content_sha256, "scenes": len(scenes), "entity_approver": rep,
                     "self_approved": self_, "sod_mode": mode, **({"self_approval_reason": sar} if self_ and sar else {})})
    from app.services.reminders import on_srs_approved
    on_srs_approved(db, s, d, cu)
    db.commit()


def _set_has_storyboard(db: Session, s: Scenario, cu: CurrentUser) -> None:
    row = db.get(ScenarioDesign, s.id)
    if row is None:
        db.add(ScenarioDesign(scenario_id=s.id, has_storyboard=True, created_by=cu.id, updated_by=cu.id))
    elif row.has_storyboard is not True:
        db.execute(update(ScenarioDesign).where(ScenarioDesign.scenario_id == s.id).values(has_storyboard=True)
                   .execution_options(synchronize_session=False))


# ------------------------------------------------------------------ storyboard (= scenario_scenes)
def _scene_dict(sc) -> dict:
    return {f: (str(getattr(sc, f)) if f == "image_att_id" and getattr(sc, f) else getattr(sc, f)) for f in SCENE_FIELDS}


def apply_scenes(db: Session, s: Scenario, items, cu: CurrentUser) -> bool:
    """Save the scene list keeping row ids (and image links) stable. Fields not sent keep their value.
    Returns True when anything changed."""
    existing = {sc.id: sc for sc in live_scenes(db, s)}
    before = [_scene_dict(sc) for sc in existing.values()]
    seen: set = set()
    rows = []
    for i, it in enumerate(items):
        vals = it.model_dump(exclude_unset=True, exclude={"id"})
        if vals.get("image_att_id"):
            a = db.get(Attachment, vals["image_att_id"])
            if a is None or a.scenario_id != s.id or (a.archived_at is not None and
                                                      (it.id not in existing or existing[it.id].image_att_id != a.id)) \
                    or a.extension not in IMAGE_EXT:
                raise _invalid("صورة المشهد يجب أن تكون صورة PNG أو JPG أو WEBP من مرفقات هذا السيناريو.",
                               "invalid_image")
        sc = existing.get(it.id) if it.id and it.id not in seen else None
        if sc is None:
            sc = ScenarioScene(scenario_id=s.id, sort_order=i, **vals)
            db.add(sc)
        else:
            for k, v in vals.items():
                setattr(sc, k, v)
            sc.sort_order = i
            seen.add(sc.id)
        rows.append(sc)
    for sid, sc in existing.items():
        if sid not in seen:
            db.delete(sc)
    db.flush()
    return before != [_scene_dict(sc) for sc in rows]


def derive_design(db: Session, s: Scenario, row: ScenarioDesign) -> None:
    """scenes_count = number of listed scenes (manual value kept while the list is empty, for older cards);
    has_storyboard = yes once an approved SRS holds a storyboard."""
    n = db.scalar(select(func.count()).select_from(ScenarioScene).where(ScenarioScene.scenario_id == s.id)) or 0
    if n:
        row.scenes_count = n
    if db.scalar(select(func.count()).select_from(SrsScene).join(SrsDocument, SrsDocument.id == SrsScene.srs_id)
                 .where(SrsDocument.scenario_id == s.id, SrsDocument.status == "approved")):
        row.has_storyboard = True


def after_scene_change(db: Session, s: Scenario, cu: CurrentUser, ip, cr=None) -> SrsDocument | None:
    """Editing the storyboard after approval opens a new draft version automatically (no commit here).
    Within a major change request: the request's own draft (created from the current approved version)."""
    if s.archived_at is not None or (cr is None and not available(s)):
        return None
    docs = _docs(db, s, cr.id if cr else None)
    if cr is not None:
        if not docs and approved_doc(db, s) is not None or docs and docs[0].status != "draft" and \
                not any(d.status == "draft" for d in docs):
            return _new_version(db, s, cu, ip, "تعديل المخطط القصصي ضمن طلب التعديل", auto=True, cr=cr)
        return None
    if docs and docs[0].status != "draft" and not any(d.status == "draft" for d in docs):
        return _new_version(db, s, cu, ip, "تعديل المخطط القصصي بعد الاعتماد", auto=True)
    return None


def save_storyboard(db: Session, s: Scenario, data, cu: CurrentUser, ip, cr_id=None) -> None:
    _need(cu, "srs.edit")
    cr = _cr(db, s, cr_id)
    _live(db, s, cr)
    row = db.get(ScenarioDesign, s.id)
    _check_version(row.version if row else 0, data.version)
    if row is None:
        row = ScenarioDesign(scenario_id=s.id, created_by=cu.id, updated_by=cu.id)
        db.add(row)
    count_before = len(live_scenes(db, s))
    changed = apply_scenes(db, s, data.scenes, cu)
    derive_design(db, s, row)
    row.updated_by, row.updated_at = cu.id, utcnow()  # the scene list belongs to the design tab: bump its version
    db.flush()
    if changed:
        auto = after_scene_change(db, s, cu, ip, cr)
        audit.record(db, "storyboard_update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=_label(s), changes={"scenes": {"from_count": count_before, "to_count": len(data.scenes)},
                                                      **({"new_srs_draft": auto.version_no} if auto else {})})
    db.commit()


# ------------------------------------------------------------------ attachment protection (A1)
def attachment_in_storyboard(db: Session, attachment_id) -> bool:
    q1 = select(ScenarioScene.id).where(ScenarioScene.image_att_id == attachment_id)
    q2 = select(SrsScene.id).join(SrsDocument, SrsDocument.id == SrsScene.srs_id).where(
        SrsScene.image_att_id == attachment_id, SrsDocument.status != "draft")
    q3 = select(SrsDocument.id).where(SrsDocument.minutes_att_id == attachment_id)
    return any(db.scalar(q.limit(1)) for q in (q1, q2, q3))


# ------------------------------------------------------------------ read model
def _names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}


def _iso(v):
    return v.isoformat() if v is not None else None


def _att_names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {a.id: a.original_name for a in db.scalars(select(Attachment).where(Attachment.id.in_(ids)))} if ids else {}


def _scene_out(sc, names: dict) -> dict:
    return {"id": str(sc.id), **{f: getattr(sc, f) for f in SCENE_FIELDS if f != "image_att_id"},
            "image_att_id": str(sc.image_att_id) if sc.image_att_id else None,
            "image_name": names.get(sc.image_att_id), "image_sha256": getattr(sc, "image_sha256", None)}


def _doc_out(d: SrsDocument, names: dict) -> dict:
    return {"id": str(d.id), "version": d.version, "version_no": d.version_no, "status": d.status,
            "change_summary": d.change_summary, "created_at": _iso(d.created_at),
            "created_by_name": names.get(d.created_by), "last_edit_by_name": names.get(d.last_edit_by),
            "updated_at": _iso(d.updated_at), "approved_at": _iso(d.approved_at),
            "approved_by_name": names.get(d.approved_by), "entity_approver": d.entity_approver,
            "approval_mtg_id": str(d.approval_mtg_id) if d.approval_mtg_id else None,
            "minutes_att_id": str(d.minutes_att_id) if d.minutes_att_id else None,
            "minutes_sha256": d.minutes_sha256, "content_sha256": d.content_sha256,
            "self_approved": d.self_approved, "self_approval_reason": d.self_appr_reason, "sod_mode": d.sod_mode,
            "language": d.language or "en"}


def payload(db: Session, s: Scenario, cu: CurrentUser, cr_id=None) -> dict:
    cr = _cr(db, s, cr_id)
    if cr is not None:
        from app.services.changes import flags
        ok = flags(cr)["srs"] or db.scalar(select(func.count()).select_from(SrsDocument).where(
            SrsDocument.change_req_id == cr.id)) > 0
        live = flags(cr)["srs"] and s.archived_at is None
        docs = _docs(db, s, cr.id)
    else:
        ok = available(s)
        live = ok and s.archived_at is None
        docs = _docs(db, s) if s.origin in ("request", "inventory") else []
    names = _names(db, {x for d in docs for x in (d.created_by, d.last_edit_by, d.approved_by)})
    has_draft = any(d.status == "draft" for d in docs)
    row = db.get(ScenarioDesign, s.id)
    scenes = live_scenes(db, s)
    att = _att_names(db, {sc.image_att_id for sc in scenes})
    images = []
    if cu.has("documents.view"):
        images = [{"id": str(a.id), "name": a.original_name} for a in db.scalars(select(Attachment).where(
            Attachment.scenario_id == s.id, Attachment.archived_at.is_(None), Attachment.extension.in_(IMAGE_EXT))
            .order_by(Attachment.created_at.desc()))]
    meetings = eligible_meetings(db, s, cr_id) if live and cu.has("srs.approve") else []
    return {
        "available": ok, "stage": s.lifecycle_stage, "origin": s.origin, "change_req_id": str(cr.id) if cr else None,
        "can": {"create": live and cu.has("srs.edit") and not has_draft, "edit": live and cu.has("srs.edit"),
                "approve": live and cu.has("srs.approve"), "upload": can_upload_storyboard(cu, s),
                "export": cu.has("documents.view")},
        "sod": {"mode": sod_mode(db)}, "me": str(cu.id),
        "versions": [_doc_out(d, names) | {"created_by": str(d.created_by) if d.created_by else None,
                                           "last_edit_by": str(d.last_edit_by) if d.last_edit_by else None}
                     for d in docs],
        "meetings": [{"id": str(m.id), "meeting_date": _iso(m.meeting_date), "subject": m.subject,
                      "entity_rep_name": m.entity_rep_name, "minutes_sha256": m.minutes_sha256} for m in meetings],
        "storyboard": {"version": row.version if row else 0, "scenes": [_scene_out(sc, att) for sc in scenes],
                       "approved_exists": any(d.status == "approved" for d in docs)},
        "images": images,
    }


def detail(db: Session, s: Scenario, d: SrsDocument) -> dict:
    names = _names(db, {d.created_by, d.last_edit_by, d.approved_by})
    if d.status == "draft":
        scenes = live_scenes(db, s)
        frozen = False
    else:
        scenes = snapshot_scenes(db, d)
        frozen = True
    att = _att_names(db, {sc.image_att_id for sc in scenes} | {d.minutes_att_id})
    m = db.get(ScenarioMeeting, d.approval_mtg_id) if d.approval_mtg_id else None
    return {
        **_doc_out(d, names), "scenario": {"id": str(s.id), "reference_no": s.reference_no, "name_ar": s.name_ar,
                                           "name_en": s.name_en},
        "minutes_name": att.get(d.minutes_att_id),
        "meeting": ({"id": str(m.id), "meeting_date": _iso(m.meeting_date), "subject": m.subject} if m else None),
        "sections": [{"section_code": x.section_code, "title": x.title, "title_en": x.title_en, "body": x.body,
                      "sort_order": x.sort_order, "chapter": chapter_of(x.section_code),
                      "source": SOURCE.get(x.section_code, "user")} for x in sections_of(db, d)],
        "scenes": [_scene_out(sc, att) for sc in scenes], "scenes_frozen": frozen,
        "history": _history(db, s, d), "card": _card_info(db, s), "template": _template_info(db, s, d),
    }


def _history(db: Session, s: Scenario, d: SrsDocument) -> list[dict]:
    """Revision history printed in the document: this version and the earlier ones of the same context."""
    rows = [x for x in _docs(db, s, d.change_req_id) if x.version_no <= d.version_no]
    if d.change_req_id and d.based_on_id and not any(x.id == d.based_on_id for x in rows):
        base = db.get(SrsDocument, d.based_on_id)
        rows += [base] if base is not None else []
    return [{"version_no": x.version_no, "status": x.status, "created_at": _iso(x.created_at),
             "approved_at": _iso(x.approved_at), "change_summary": x.change_summary}
            for x in sorted(rows, key=lambda r: r.version_no)]


def _card_info(db: Session, s: Scenario) -> dict:
    adm = db.get(ScenarioAdministrative, s.id)
    t = db.get(ScenarioTechnical, s.id)
    return {"requesting_entity": _ref_name(db, adm.requesting_entity_id) if adm else None,
            "technology": _ref_name(db, t.technology_id) if t else None,
            "headset": (t.headset_type if t else None) or ("، ".join(_devices(db, s)) or None)}


def _template_info(db: Session, s: Scenario, d=None) -> dict:
    from app.services.customization import print_config
    from app.services.srs_template import approval_text, signatories
    cfg = doc_settings(db)
    pc = print_config(db)
    entity = _card_info(db, s)["requesting_entity"]
    lang = (getattr(d, "language", None) or "en") if d is not None else cfg["srs_language"]
    return {"language": lang, "org_name": cfg["srs_org_name"], "center_name": cfg["srs_center_name"],
            "dept_name": cfg["srs_dept_name"], "doc_title": f"{cfg['srs_doc_title']} {s.name_ar}",
            "approval_text": approval_text(cfg, s.name_ar, entity), "signatories": signatories(cfg),
            "print": {k: pc[k] for k in ("colors", "org_position", "show_center", "footer_text")}}


def log_output(db: Session, s: Scenario, d: SrsDocument, kind: str, cu: CurrentUser, ip) -> None:
    audit.record(db, "srs_export", user=cu.user, ip=ip, entity_type="srs_document", entity_id=d.id,
                 entity_label=_label(s), changes={"version_no": d.version_no, "status": d.status, "format": kind})
    db.commit()
