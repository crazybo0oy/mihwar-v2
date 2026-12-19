"""Scenario registry business logic: reference numbers, card assembly, per-tab saving, archive."""
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session, aliased
from sqlalchemy.orm.attributes import set_committed_value

from app.core.config import get_settings
from app.core.errors import AppError, Conflict
from app.services.counters import lock_counter
from app.models.base import utcnow
from app.models.identity import User
from app.models.organization import Department, ReferenceData
from app.models.evaluation import ScenarioEvaluation
from app.models.scenario import (
    Attachment, ReferenceCounter, Scenario, ScenarioAdministrative, ScenarioCourse, ScenarioDesign, ScenarioDevice,
    ScenarioFile,
    ScenarioImpactRecord, ScenarioObjective, ScenarioResults, ScenarioScene, ScenarioSkill, ScenarioTechnical,
    ScenarioTraining, ScenarioUsageProfile, ScenarioUsageRecord,
)
from app.models.system import SystemSetting
from app.security.deps import CurrentUser
from app.security.catalog import ADMIN_ROLE
from app.services import access, audit, completeness, lifecycle, workflow

# --------------------------------------------------------------------------------------------
# Search normalisation (portable: computed in Python, stored in scenarios.search_text)
# --------------------------------------------------------------------------------------------
_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})


def normalize(text: str | None) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", text)
    t = _AR_DIACRITICS.sub("", t).translate(_AR_MAP).lower()
    return " ".join(t.split())


def _search_text(s: Scenario) -> str:
    parts = [s.reference_no, s.name_ar, s.name_en, s.keywords, (s.description or "")[:800]]
    return normalize(" ".join(p for p in parts if p))[:2000]


# --------------------------------------------------------------------------------------------
# Reference numbers: MIH-SC-YYYY-NNNN, counter row locked with SELECT ... FOR UPDATE
# --------------------------------------------------------------------------------------------
def next_reference_no(db: Session) -> str:
    year = datetime.now(ZoneInfo(get_settings().display_timezone)).year
    prefix = db.scalar(select(SystemSetting.value).where(SystemSetting.key == "reference_prefix")) or "MIH-SC"
    key = f"scenario:{year}"
    counter = lock_counter(db, key)
    while True:  # skip numbers already taken by imported records that kept their original reference
        counter.last_value += 1
        ref = f"{prefix}-{year}-{counter.last_value:04d}"
        if db.scalar(select(Scenario.id).where(Scenario.reference_no == ref)) is None:
            break
    db.flush()
    return ref


# --------------------------------------------------------------------------------------------
# Section configuration
# --------------------------------------------------------------------------------------------
SECTION_MODELS = {
    "administrative": ScenarioAdministrative,
    "training": ScenarioTraining,
    "design": ScenarioDesign,
    "technical": ScenarioTechnical,
    "usage": ScenarioUsageProfile,
    "results": ScenarioResults,
}

# field -> reference_data category
REF_FIELDS = {
    "main_category_id": "scenario_category",
    "sub_category_id": "scenario_subcategory",
    "training_type_id": "training_type",
    "virtual_type_id": "virtual_type",
    "simulation_type_id": "simulation_type",
    "operational_status_id": "operational_status",
    "priority_id": "priority",
    "requesting_entity_id": "entity",
    "beneficiary_entity_id": "entity",
    "target_group_id": "target_group",
    "technology_id": "technology",
    "engine_id": "dev_engine",
    "skill_id": "skill",
    "course_id": "course",
    "device_id": "device",
    "file_type_id": "scenario_file_type",
    "document_type_id": "document_type",
}
DEPT_FIELDS = {"sector_id": "sector", "department_id": "department", "section_id": "section"}

CHILD_LISTS = {
    "training": {"objectives": ScenarioObjective, "skills": ScenarioSkill, "courses": ScenarioCourse},
    "design": {"scenes": ScenarioScene},
    "technical": {"devices": ScenarioDevice, "files": ScenarioFile},
}

_SKIP_COLS = {"scenario_id", "id", "created_at", "created_by", "archived_at", "archived_by", "search_text"}


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, UUID):
        return str(v)
    return v


def row_dict(obj, skip=_SKIP_COLS) -> dict:
    return {c.key: _plain(getattr(obj, c.key)) for c in obj.__table__.columns if c.key not in skip}


def _check_version(current: int, sent: int) -> None:
    if current != sent:
        raise Conflict("تم تعديل هذا القسم من مستخدم آخر. يرجى تحديث البطاقة وإعادة المحاولة.", code="version_conflict")


def _validate_refs(db: Session, values: dict, current: dict | None = None) -> None:
    """Reference values must exist in the right category; newly chosen ones must be active."""
    current = current or {}
    for field, category in REF_FIELDS.items():
        rid = values.get(field)
        if rid is None:
            continue
        item = db.get(ReferenceData, rid)
        if item is None or item.category != category:
            raise AppError("قيمة غير صحيحة في أحد الحقول المرجعية.", code="invalid_reference", status_code=422)
        unchanged = str(current.get(field)) == str(rid)
        if not unchanged and (not item.is_active or item.archived_at is not None):
            raise AppError(f"الخيار «{item.name_ar}» معطل ولا يمكن اختياره.", code="inactive_reference", status_code=422)
    for field, level in DEPT_FIELDS.items():
        did = values.get(field)
        if did is None:
            continue
        dep = db.get(Department, did)
        if dep is None or dep.level_code != level:
            raise AppError("قيمة غير صحيحة في حقول الهيكل التنظيمي.", code="invalid_department", status_code=422)
        unchanged = str(current.get(field)) == str(did)
        if not unchanged and (not dep.is_active or dep.archived_at is not None):
            raise AppError(f"الجهة «{dep.name_ar}» معطلة ولا يمكن اختيارها.", code="inactive_department", status_code=422)


def _touch_data_status(s: Scenario) -> None:
    if s.data_status == "not_started":
        s.data_status = "in_progress"


def _touch_scenario(db: Session, s: Scenario, cu: CurrentUser) -> None:
    """Record activity on the scenario row without bumping its optimistic-lock version.

    Saving one tab must not make another user's open basic-data form stale.
    """
    values = {"updated_at": utcnow(), "updated_by": cu.id}
    if s.data_status == "not_started":
        values["data_status"] = "in_progress"
    db.execute(update(Scenario).where(Scenario.id == s.id).values(**values).execution_options(synchronize_session=False))
    for k, v in values.items():
        set_committed_value(s, k, v)


# --------------------------------------------------------------------------------------------
# Create / basic tab
# --------------------------------------------------------------------------------------------
def create_scenario(db: Session, data, cu: CurrentUser, ip: str | None) -> Scenario:
    """Create a card. origin='request' (default) = a new design request registered on behalf of a requesting
    entity (mandatory); origin='inventory' = an existing scenario registered for the inventory."""
    values = data.model_dump()
    _validate_refs(db, values)
    _check_subcategory(db, values)
    origin = values.pop("origin")
    requesting_entity_id = values.pop("requesting_entity_id")
    stage = "new_request" if origin == "request" else lifecycle.inventory_stage(db, values.get("operational_status_id"))
    s = Scenario(reference_no=next_reference_no(db), created_by=cu.id, updated_by=cu.id, origin=origin,
                 lifecycle_stage=stage, **values)
    s.search_text = _search_text(s)
    db.add(s)
    db.flush()
    if requesting_entity_id:
        db.add(ScenarioAdministrative(scenario_id=s.id, requesting_entity_id=requesting_entity_id,
                                      created_by=cu.id, updated_by=cu.id))
    if origin == "request":
        from app.models.lifecycle import ScenarioRequest
        db.add(ScenarioRequest(scenario_id=s.id, request_date=workflow.today_local(), created_by=cu.id,
                               updated_by=cu.id))
    lifecycle.record_history(db, s, None, stage, "create", cu.id)
    db.flush()
    after = row_dict(s)
    if requesting_entity_id:
        after["requesting_entity_id"] = str(requesting_entity_id)
    audit.record(db, "create", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=f"{s.reference_no} – {s.name_ar}", changes={"after": after})
    db.commit()
    return s


def _check_subcategory(db: Session, values: dict) -> None:
    sub, main = values.get("sub_category_id"), values.get("main_category_id")
    if sub:
        item = db.get(ReferenceData, sub)
        if item and item.parent_id and main and str(item.parent_id) != str(main):
            raise AppError("التصنيف الفرعي لا يتبع التصنيف الرئيسي المختار.", code="invalid_subcategory", status_code=422)


def update_basic(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None) -> Scenario:
    access.ensure_edit_section(cu, s, "basic")
    _check_version(s.version, data.version)
    values = data.model_dump(exclude={"version"})
    before = row_dict(s)
    _validate_refs(db, values, before)
    _check_subcategory(db, values)
    for k, v in values.items():
        setattr(s, k, v)
    s.search_text = _search_text(s)
    s.updated_by = cu.id
    _touch_data_status(s)
    db.flush()
    lifecycle.sync_inventory_stage(db, s, cu)
    workflow.mark_section_activity(db, s, "basic", cu)
    changes = audit.diff(before, row_dict(s))
    changes.pop("version", None), changes.pop("updated_at", None), changes.pop("updated_by", None)
    if changes:
        audit.record(db, "update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=f"{s.reference_no} – {s.name_ar}", changes={"section": "basic", **changes})
    db.commit()
    return s


# --------------------------------------------------------------------------------------------
# Other tabs (1:1 detail rows + child lists)
# --------------------------------------------------------------------------------------------
def _children(db: Session, model, scenario_id) -> list:
    return list(db.scalars(select(model).where(model.scenario_id == scenario_id).order_by(model.sort_order)))


def _child_dicts(db: Session, model, scenario_id) -> list[dict]:
    return [row_dict(c, skip={"scenario_id", "created_at"}) for c in _children(db, model, scenario_id)]


def save_section(db: Session, s: Scenario, section: str, data, cu: CurrentUser, ip: str | None) -> None:
    access.ensure_edit_section(cu, s, section)
    model = SECTION_MODELS[section]
    lists = CHILD_LISTS.get(section, {})
    payload = data.model_dump(exclude={"version", *lists.keys()})
    row = db.get(model, s.id)
    before = row_dict(row) if row else {}
    before_lists = {name: _child_dicts(db, m, s.id) for name, m in lists.items()}
    if row is None:
        if data.version != 0:
            raise Conflict("تم إنشاء هذا القسم من مستخدم آخر. يرجى تحديث البطاقة.", code="version_conflict")
        row = model(scenario_id=s.id, created_by=cu.id)
        db.add(row)
    else:
        _check_version(row.version, data.version)
    _validate_refs(db, payload, before)
    for k, v in payload.items():
        setattr(row, k, v)
    row.updated_by = cu.id

    scenes_changed = False
    for name, child_model in lists.items():
        items = getattr(data, name)
        for it in items:
            _validate_refs(db, it.model_dump())
        if child_model is ScenarioScene:
            # 2.0.0-b3: scenes are the storyboard; rows keep their id (image links survive saves)
            from app.services import srs
            scenes_changed = srs.apply_scenes(db, s, items, cu)
            continue
        db.execute(delete(child_model).where(child_model.scenario_id == s.id))
        for i, it in enumerate(items):
            db.add(child_model(scenario_id=s.id, sort_order=i, **it.model_dump()))
    if lists:
        row.updated_at = utcnow()  # child-only edits still bump the tab version
    if section == "design":
        from app.services import srs
        db.flush()
        srs.derive_design(db, s, row)  # scenes_count / has_storyboard are derived
        if scenes_changed:
            srs.after_scene_change(db, s, cu, ip)

    db.flush()
    _touch_scenario(db, s, cu)
    workflow.mark_section_activity(db, s, section, cu)

    changes = audit.diff(before, row_dict(row))
    for k in ("version", "updated_at", "updated_by"):
        changes.pop(k, None)
    for name, child_model in lists.items():
        after = [{k: v for k, v in c.items() if k not in ("id",)} for c in _child_dicts(db, child_model, s.id)]
        prev = [{k: v for k, v in c.items() if k not in ("id",)} for c in before_lists[name]]
        if after != prev:
            changes[name] = {"from_count": len(prev), "to_count": len(after)}
    if changes:
        audit.record(db, "update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=f"{s.reference_no} – {s.name_ar}", changes={"section": section, **changes})
    db.commit()


# --------------------------------------------------------------------------------------------
# Archive / restore
# --------------------------------------------------------------------------------------------
def archive(db: Session, s: Scenario, version: int, cu: CurrentUser, ip: str | None) -> Scenario:
    access.ensure_view(cu, s)
    _check_version(s.version, version)
    if s.archived_at is not None:
        raise Conflict("السيناريو مؤرشف مسبقا.")
    s.archived_at, s.archived_by, s.updated_by = utcnow(), cu.id, cu.id
    audit.record(db, "archive", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=f"{s.reference_no} – {s.name_ar}")
    db.commit()
    return s


def restore(db: Session, s: Scenario, version: int, cu: CurrentUser, ip: str | None) -> Scenario:
    access.ensure_view(cu, s)
    _check_version(s.version, version)
    if s.archived_at is None:
        raise Conflict("السيناريو غير مؤرشف.")
    s.archived_at, s.archived_by, s.updated_by = None, None, cu.id
    audit.record(db, "restore", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                 entity_label=f"{s.reference_no} – {s.name_ar}")
    db.commit()
    return s


# --------------------------------------------------------------------------------------------
# Usage records (tab 6) and impact records (tab 7)
# --------------------------------------------------------------------------------------------
def usage_summary(db: Session, scenario_id) -> dict:
    R = ScenarioUsageRecord
    row = db.execute(
        select(
            func.count(R.id), func.sum(R.runs_count), func.sum(R.sessions_count), func.sum(R.trainees_count),
            func.max(R.trainers_count), func.sum(R.training_hours), func.sum(R.courses_count), func.max(R.period_end),
            func.count(R.sessions_count), func.count(R.training_hours),
        ).where(R.scenario_id == scenario_id, R.archived_at.is_(None))
    ).one()
    count, runs, sessions, trainees, trainers, hours, courses, last, n_sessions, n_hours = row
    avg = None
    if sessions and hours is not None and n_sessions == n_hours and sessions > 0:
        avg = round(float(hours) / sessions, 2)
    return {
        "records_count": count,
        "runs_total": runs, "sessions_total": sessions, "trainees_total": trainees,
        "trainers_max": trainers, "hours_total": float(hours) if hours is not None else None,
        "courses_total": courses, "avg_session_hours": avg,
        "last_used": last.isoformat() if last else None,
    }


def add_usage_record(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None) -> ScenarioUsageRecord:
    access.ensure_edit_section(cu, s, "usage")
    r = ScenarioUsageRecord(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, **data.model_dump())
    db.add(r)
    db.flush()
    _touch_scenario(db, s, cu)
    workflow.mark_section_activity(db, s, "usage", cu)
    audit.record(db, "create", user=cu.user, ip=ip, entity_type="usage_record", entity_id=r.id,
                 entity_label=s.reference_no, changes={"after": row_dict(r)})
    db.commit()
    return r


def update_usage_record(db: Session, s: Scenario, r: ScenarioUsageRecord, data, cu: CurrentUser, ip: str | None):
    access.ensure_edit_section(cu, s, "usage")
    _check_version(r.version, data.version)
    before = row_dict(r)
    for k, v in data.model_dump(exclude={"version"}).items():
        setattr(r, k, v)
    r.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, row_dict(r))
    for k in ("version", "updated_at", "updated_by"):
        changes.pop(k, None)
    workflow.mark_section_activity(db, s, "usage", cu)
    audit.record(db, "update", user=cu.user, ip=ip, entity_type="usage_record", entity_id=r.id,
                 entity_label=s.reference_no, changes=changes)
    db.commit()
    return r


def archive_child(db: Session, s: Scenario, obj, version: int, entity_type: str, section: str,
                  cu: CurrentUser, ip: str | None) -> None:
    access.ensure_edit_section(cu, s, section)
    _check_version(obj.version, version)
    obj.archived_at, obj.archived_by, obj.updated_by = utcnow(), cu.id, cu.id
    workflow.mark_section_activity(db, s, section, cu)
    audit.record(db, "archive", user=cu.user, ip=ip, entity_type=entity_type, entity_id=obj.id,
                 entity_label=s.reference_no)
    db.commit()


def add_impact(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None) -> ScenarioImpactRecord:
    access.ensure_edit_section(cu, s, "results")
    r = ScenarioImpactRecord(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, **data.model_dump())
    db.add(r)
    db.flush()
    _touch_scenario(db, s, cu)
    workflow.mark_section_activity(db, s, "results", cu)
    audit.record(db, "create", user=cu.user, ip=ip, entity_type="impact_record", entity_id=r.id,
                 entity_label=s.reference_no, changes={"after": row_dict(r)})
    db.commit()
    return r


def update_impact(db: Session, s: Scenario, r: ScenarioImpactRecord, data, cu: CurrentUser, ip: str | None):
    access.ensure_edit_section(cu, s, "results")
    _check_version(r.version, data.version)
    before = row_dict(r)
    for k, v in data.model_dump(exclude={"version"}).items():
        setattr(r, k, v)
    r.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, row_dict(r))
    for k in ("version", "updated_at", "updated_by"):
        changes.pop(k, None)
    workflow.mark_section_activity(db, s, "results", cu)
    audit.record(db, "update", user=cu.user, ip=ip, entity_type="impact_record", entity_id=r.id,
                 entity_label=s.reference_no, changes=changes)
    db.commit()
    return r


# --------------------------------------------------------------------------------------------
# Card assembly
# --------------------------------------------------------------------------------------------
def _user_names(db: Session, ids: set) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {str(u.id): u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))}


def build_card(db: Session, s: Scenario, cu: CurrentUser) -> dict:
    sections = {}
    user_ids = {s.created_by, s.updated_by}
    for name, model in SECTION_MODELS.items():
        row = db.get(model, s.id)
        data = row_dict(row) if row else {"version": 0}
        if row:
            user_ids.add(row.updated_by)
        for lname, lmodel in CHILD_LISTS.get(name, {}).items():
            data[lname] = _child_dicts(db, lmodel, s.id)
        sections[name] = data
    usage_records = [row_dict(r, skip={"scenario_id", "created_by", "archived_by"}) for r in db.scalars(
        select(ScenarioUsageRecord).where(ScenarioUsageRecord.scenario_id == s.id, ScenarioUsageRecord.archived_at.is_(None))
        .order_by(ScenarioUsageRecord.period_start.desc()))]
    impact_records = [row_dict(r, skip={"scenario_id", "created_by", "archived_by"}) for r in db.scalars(
        select(ScenarioImpactRecord).where(ScenarioImpactRecord.scenario_id == s.id, ScenarioImpactRecord.archived_at.is_(None))
        .order_by(ScenarioImpactRecord.record_kind, ScenarioImpactRecord.created_at))]
    attachments_count = db.scalar(select(func.count()).select_from(Attachment).where(
        Attachment.scenario_id == s.id, Attachment.archived_at.is_(None))) or 0
    cover = db.scalar(select(Attachment.id).where(
        Attachment.scenario_id == s.id, Attachment.archived_at.is_(None), Attachment.is_cover.is_(True))
        .order_by(Attachment.created_at.desc()).limit(1))

    # Labels for every referenced option (including inactive ones, so history stays readable).
    ref_ids, dep_ids = set(), set()
    blobs = [row_dict(s), *sections.values()]
    for blob in blobs:
        for k, v in blob.items():
            if k in REF_FIELDS and v:
                ref_ids.add(v)
            if k in DEPT_FIELDS and v:
                dep_ids.add(v)
            if isinstance(v, list):
                for c in v:
                    for ck, cv in c.items():
                        if ck in REF_FIELDS and cv:
                            ref_ids.add(cv)
    refs = {str(r.id): {"name_ar": r.name_ar, "code": r.code, "is_active": r.is_active and r.archived_at is None}
            for r in db.scalars(select(ReferenceData).where(ReferenceData.id.in_(ref_ids)))} if ref_ids else {}
    deps = {str(d.id): {"name_ar": d.name_ar, "is_active": d.is_active}
            for d in db.scalars(select(Department).where(Department.id.in_(dep_ids)))} if dep_ids else {}
    names = _user_names(db, user_ids)
    basic = row_dict(s)
    basic["created_at"] = s.created_at.isoformat() if s.created_at else None
    basic["archived_at"] = s.archived_at.isoformat() if s.archived_at else None
    basic["created_by_name"] = names.get(str(s.created_by))
    basic["updated_by_name"] = names.get(str(s.updated_by))
    return {
        "id": str(s.id),
        "reference_no": s.reference_no,
        "basic": basic,
        "sections": sections,
        "usage_records": usage_records,
        "usage_summary": usage_summary(db, s.id),
        "impact_records": impact_records,
        "attachments_count": attachments_count,
        "cover_attachment_id": str(cover) if cover else None,
        "refs": refs,
        "departments": deps,
        "permissions": {
            **{sec: access.can_edit_section(cu, s, sec) for sec in access.SECTION_PERMS},
            "archive": cu.has("scenarios.archive") and access.can_view(cu, s),
            "delete": cu.has("scenarios.archive") and ADMIN_ROLE in cu.role_codes,
            "upload": cu.has("documents.upload") and s.archived_at is None and s.data_status != "approved",
            "view_documents": cu.has("documents.view"),
        },
        "edit_block_reasons": {sec: access.edit_block_reason(cu, s, sec) for sec in access.SECTION_PERMS},
        "workflow": {
            "actions": workflow.allowed_actions(db, cu, s),
            "history": workflow.history(db, s),
            "comments": workflow.comments(db, s),
            "my_sections": sorted(access.assigned_sections(cu, s)),
            "assignments": workflow.list_assignments(db, scenario_id=s.id, page_size=100)[0],
        },
        "completeness": completeness.compute(db, s),
        "lifecycle": lifecycle.card_block(db, s, cu),
        # 2.1.0: the documentation path marks "evaluation" done once an evaluation is approved
        "evaluation_done": bool(db.scalar(select(func.count()).select_from(ScenarioEvaluation).where(
            ScenarioEvaluation.scenario_id == s.id, ScenarioEvaluation.status == "approved",
            ScenarioEvaluation.archived_at.is_(None)))),
    }


# --------------------------------------------------------------------------------------------
# Registry list
# --------------------------------------------------------------------------------------------
SORTS = {
    "reference_no": Scenario.reference_no, "name_ar": Scenario.name_ar,
    "updated_at": Scenario.updated_at, "created_at": Scenario.created_at,
}


def list_scenarios(db: Session, cu: CurrentUser, *, q=None, operational_status_id=None, main_category_id=None,
                   technology_id=None, engine_id=None, beneficiary_entity_id=None, data_status=None,
                   year=None, status="current", sort="-updated_at", page=1, page_size=20,
                   lifecycle_stage=None, stage_group=None, origin=None, priority_id=None,
                   requesting_entity_id=None, self_approved=None, only_ids=None):
    from app.models.lifecycle import ScenarioRequest
    St, Cat, Tech, Ben, Pri, Req = (aliased(ReferenceData) for _ in range(6))
    A, T, RQ = ScenarioAdministrative, ScenarioTechnical, ScenarioRequest
    qy = (
        select(Scenario, St.name_ar, St.code, Cat.name_ar, Tech.name_ar, Ben.name_ar, Pri.name_ar, Pri.code,
               Req.name_ar, RQ.self_approved)
        .outerjoin(St, St.id == Scenario.operational_status_id)
        .outerjoin(Cat, Cat.id == Scenario.main_category_id)
        .outerjoin(T, T.scenario_id == Scenario.id)
        .outerjoin(Tech, Tech.id == T.technology_id)
        .outerjoin(A, A.scenario_id == Scenario.id)
        .outerjoin(Ben, Ben.id == A.beneficiary_entity_id)
        .outerjoin(Req, Req.id == A.requesting_entity_id)
        .outerjoin(Pri, Pri.id == Scenario.priority_id)
        .outerjoin(RQ, RQ.scenario_id == Scenario.id)
        .where(access.visibility_filter(cu))
    )
    if q:
        terms = normalize(q).split()
        for term in terms[:8]:
            qy = qy.where(or_(Scenario.search_text.like(f"%{term}%"),
                              func.lower(Scenario.reference_no).like(f"%{term}%")))
    filters = {
        Scenario.operational_status_id: operational_status_id, Scenario.main_category_id: main_category_id,
        T.technology_id: technology_id, T.engine_id: engine_id, A.beneficiary_entity_id: beneficiary_entity_id,
        Scenario.data_status: data_status, Scenario.lifecycle_stage: lifecycle_stage, Scenario.origin: origin,
        Scenario.priority_id: priority_id, A.requesting_entity_id: requesting_entity_id,
    }
    for col, val in filters.items():
        if val:
            qy = qy.where(col == val)
    if stage_group == "requests":
        qy = qy.where(Scenario.lifecycle_stage.in_(lifecycle.REQUEST_STAGES))
    elif stage_group == "pipeline":
        qy = qy.where(Scenario.lifecycle_stage.in_(("approved_for_execution", "in_development", "acceptance")))
    elif stage_group == "in_service":
        qy = qy.where(Scenario.lifecycle_stage == "in_service")
    if self_approved:
        qy = qy.where(RQ.self_approved.is_(True))
    if only_ids is not None:  # 2.1.0: drill-down from a dashboard figure
        qy = qy.where(Scenario.id.in_(list(only_ids) or [None]))
    if year:
        qy = qy.where(func.extract("year", func.coalesce(Scenario.dev_end_date, Scenario.created_on)) == year)
    if status == "archived":
        qy = qy.where(Scenario.archived_at.is_not(None))
    elif status != "all":
        qy = qy.where(Scenario.archived_at.is_(None))
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    col = SORTS.get(sort.lstrip("-"), Scenario.updated_at)
    order = col.desc() if sort.startswith("-") else col.asc()
    rows = db.execute(qy.order_by(order, Scenario.reference_no).offset((page - 1) * page_size).limit(page_size)).all()
    items = [{
        "id": s.id, "reference_no": s.reference_no, "name_ar": s.name_ar, "name_en": s.name_en,
        "operational_status": st, "operational_status_code": st_code, "main_category": cat, "technology": tech,
        "beneficiary": ben, "data_status": s.data_status, "is_demo": s.is_demo,
        "lifecycle_stage": s.lifecycle_stage, "origin": s.origin, "priority": pri, "priority_code": pri_code,
        "requesting": req, "self_approved": bool(self_ok),
        "updated_at": s.updated_at.isoformat(), "archived_at": s.archived_at.isoformat() if s.archived_at else None,
        "version": s.version,
    } for s, st, st_code, cat, tech, ben, pri, pri_code, req, self_ok in rows]
    return items, total
