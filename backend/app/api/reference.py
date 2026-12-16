"""Reference lists and organisation structure management."""
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, Conflict, NotFound
from app.models.organization import Department, ReferenceData
from app.schemas.reference import DepartmentCreate, DepartmentUpdate, RefItemCreate, RefItemUpdate
from app.security.deps import CurrentUser, get_current_user, require_permission
from app.security.sessions import client_ip
from app.services import audit
from app.services.reference_catalog import CATEGORIES
from app.services.scenarios import row_dict

router = APIRouter(tags=["البيانات المرجعية"])

PARENT_LEVEL = {"sector": None, "department": "sector", "section": "department"}


def _item_out(r: ReferenceData) -> dict:
    return {"id": str(r.id), "category": r.category, "code": r.code, "name_ar": r.name_ar, "name_en": r.name_en,
            "description": r.description, "parent_id": str(r.parent_id) if r.parent_id else None,
            "sort_order": r.sort_order, "is_active": r.is_active, "is_system": r.is_system, "is_demo": r.is_demo,
            "version": r.version}


def _dept_out(d: Department) -> dict:
    return {"id": str(d.id), "code": d.code, "name_ar": d.name_ar, "name_en": d.name_en, "level_code": d.level_code,
            "parent_id": str(d.parent_id) if d.parent_id else None, "is_active": d.is_active, "is_demo": d.is_demo,
            "version": d.version}


@router.get("/reference/categories", summary="فئات القوائم المرجعية")
def categories(_: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    counts = dict(db.execute(select(ReferenceData.category, func.count()).where(ReferenceData.archived_at.is_(None))
                             .group_by(ReferenceData.category)).all())
    return [{"code": c, "name_ar": n, "parent_category": p, "count": counts.get(c, 0)} for c, (n, p) in CATEGORIES.items()]


@router.get("/reference/options", summary="الخيارات الفعالة لنماذج الإدخال")
def options(category: list[str] = Query(...), _: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    cats = [c for c in category if c in CATEGORIES]
    rows = db.scalars(select(ReferenceData).where(
        ReferenceData.category.in_(cats), ReferenceData.is_active.is_(True), ReferenceData.archived_at.is_(None))
        .order_by(ReferenceData.category, ReferenceData.sort_order, ReferenceData.name_ar))
    out: dict[str, list] = {c: [] for c in cats}
    for r in rows:
        out[r.category].append({"id": str(r.id), "code": r.code, "name_ar": r.name_ar,
                                "parent_id": str(r.parent_id) if r.parent_id else None})
    return out


@router.get("/reference/items", summary="عناصر قائمة مرجعية")
def items(category: str, include_inactive: bool = True,
          _: CurrentUser = Depends(require_permission("reference.manage")), db: Session = Depends(get_db)):
    if category not in CATEGORIES:
        raise NotFound("القائمة غير موجودة.")
    q = select(ReferenceData).where(ReferenceData.category == category, ReferenceData.archived_at.is_(None))
    if not include_inactive:
        q = q.where(ReferenceData.is_active.is_(True))
    return [_item_out(r) for r in db.scalars(q.order_by(ReferenceData.sort_order, ReferenceData.name_ar))]


def _check_parent(db: Session, category: str, parent_id) -> None:
    parent_cat = CATEGORIES[category][1]
    if parent_id is None:
        return
    p = db.get(ReferenceData, parent_id)
    if parent_cat is None or p is None or p.category != parent_cat:
        raise AppError("العنصر الأب غير صحيح لهذه القائمة.", code="invalid_parent", status_code=422)


@router.post("/reference/items", status_code=201, summary="إضافة عنصر مرجعي")
def create_item(data: RefItemCreate, request: Request, cu: CurrentUser = Depends(require_permission("reference.manage")),
                db: Session = Depends(get_db)):
    if data.category not in CATEGORIES:
        raise NotFound("القائمة غير موجودة.")
    _check_parent(db, data.category, data.parent_id)
    code = data.code or f"c-{uuid.uuid4().hex[:10]}"
    if db.scalar(select(ReferenceData.id).where(ReferenceData.category == data.category, ReferenceData.code == code)):
        raise Conflict("الرمز مستخدم مسبقا في هذه القائمة.", code="duplicate_code")
    dup = db.scalar(select(ReferenceData.id).where(ReferenceData.category == data.category,
                                                   ReferenceData.name_ar == data.name_ar, ReferenceData.archived_at.is_(None)))
    if dup:
        raise Conflict("يوجد عنصر بالاسم نفسه في هذه القائمة.", code="duplicate_name")
    r = ReferenceData(category=data.category, code=code, name_ar=data.name_ar, name_en=data.name_en,
                      description=data.description, parent_id=data.parent_id, sort_order=data.sort_order,
                      created_by=cu.id, updated_by=cu.id)
    db.add(r)
    db.flush()
    audit.record(db, "create", user=cu.user, ip=client_ip(request), entity_type="reference", entity_id=r.id,
                 entity_label=f"{CATEGORIES[r.category][0]}: {r.name_ar}")
    db.commit()
    return _item_out(r)


@router.put("/reference/items/{item_id}", summary="تعديل أو تعطيل عنصر مرجعي")
def update_item(item_id: UUID, data: RefItemUpdate, request: Request,
                cu: CurrentUser = Depends(require_permission("reference.manage")), db: Session = Depends(get_db)):
    r = db.get(ReferenceData, item_id)
    if r is None or r.archived_at is not None:
        raise NotFound("العنصر غير موجود.")
    if r.version != data.version:
        raise Conflict("تم تعديل هذا العنصر من مستخدم آخر. يرجى التحديث.", code="version_conflict")
    _check_parent(db, r.category, data.parent_id)
    before = row_dict(r)
    for k in ("name_ar", "name_en", "description", "parent_id", "sort_order", "is_active"):
        setattr(r, k, getattr(data, k))
    r.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, row_dict(r))
    for k in ("version", "updated_at", "updated_by"):
        changes.pop(k, None)
    if changes:
        audit.record(db, "update", user=cu.user, ip=client_ip(request), entity_type="reference", entity_id=r.id,
                     entity_label=f"{CATEGORIES[r.category][0]}: {r.name_ar}", changes=changes)
    db.commit()
    return _item_out(r)


# ---------------- organisation structure ----------------
@router.get("/departments", summary="الهيكل التنظيمي")
def list_departments(include_inactive: bool = False, _: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    q = select(Department).where(Department.archived_at.is_(None))
    if not include_inactive:
        q = q.where(Department.is_active.is_(True))
    return [_dept_out(d) for d in db.scalars(q.order_by(Department.level_code, Department.name_ar))]


def _check_dept_parent(db: Session, level: str, parent_id) -> None:
    want = PARENT_LEVEL[level]
    if want is None:
        if parent_id is not None:
            raise AppError("القطاع لا يتبع جهة أعلى.", code="invalid_parent", status_code=422)
        return
    if parent_id is None:
        raise AppError("يجب تحديد الجهة الأعلى.", code="parent_required", status_code=422)
    p = db.get(Department, parent_id)
    if p is None or p.level_code != want:
        raise AppError("الجهة الأعلى غير صحيحة لهذا المستوى.", code="invalid_parent", status_code=422)


@router.post("/departments", status_code=201, summary="إضافة جهة تنظيمية")
def create_department(data: DepartmentCreate, request: Request,
                      cu: CurrentUser = Depends(require_permission("reference.manage")), db: Session = Depends(get_db)):
    _check_dept_parent(db, data.level_code, data.parent_id)
    code = (data.code or f"{data.level_code[:3]}-{uuid.uuid4().hex[:8]}").upper()
    if db.scalar(select(Department.id).where(Department.code == code)):
        raise Conflict("الرمز مستخدم مسبقا.", code="duplicate_code")
    d = Department(code=code, name_ar=data.name_ar, name_en=data.name_en, level_code=data.level_code,
                   parent_id=data.parent_id, created_by=cu.id, updated_by=cu.id)
    db.add(d)
    db.flush()
    audit.record(db, "create", user=cu.user, ip=client_ip(request), entity_type="department", entity_id=d.id,
                 entity_label=d.name_ar)
    db.commit()
    return _dept_out(d)


@router.put("/departments/{dep_id}", summary="تعديل أو تعطيل جهة تنظيمية")
def update_department(dep_id: UUID, data: DepartmentUpdate, request: Request,
                      cu: CurrentUser = Depends(require_permission("reference.manage")), db: Session = Depends(get_db)):
    d = db.get(Department, dep_id)
    if d is None or d.archived_at is not None:
        raise NotFound("الجهة غير موجودة.")
    if d.version != data.version:
        raise Conflict("تم تعديل هذه الجهة من مستخدم آخر. يرجى التحديث.", code="version_conflict")
    if data.level_code != d.level_code:
        raise AppError("لا يمكن تغيير مستوى الجهة بعد إنشائها.", code="level_locked", status_code=422)
    _check_dept_parent(db, d.level_code, data.parent_id)
    before = row_dict(d)
    for k in ("name_ar", "name_en", "parent_id", "is_active"):
        setattr(d, k, getattr(data, k))
    d.updated_by = cu.id
    db.flush()
    changes = audit.diff(before, row_dict(d))
    for k in ("version", "updated_at", "updated_by"):
        changes.pop(k, None)
    if changes:
        audit.record(db, "update", user=cu.user, ip=client_ip(request), entity_type="department", entity_id=d.id,
                     entity_label=d.name_ar, changes=changes)
    db.commit()
    return _dept_out(d)
