"""Scenario registry and scenario card (tabs 1–7)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFound
from app.models.scenario import Scenario, ScenarioImpactRecord, ScenarioUsageRecord
from app.schemas.scenarios import (
    AdministrativeIn, BasicCreate, BasicUpdate, DesignIn, ImpactIn, ImpactUpdate, ResultsIn, ScenarioPage,
    TechnicalIn, TrainingIn, UsageProfileIn, UsageRecordIn, UsageRecordUpdate, VersionOnly,
)
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access
from app.services import scenarios as svc
from app.services.scenarios import row_dict

router = APIRouter(prefix="/scenarios", tags=["السيناريوهات"])
_REC_SKIP = {"scenario_id", "created_by", "archived_by"}


def _rec(r) -> dict:
    return row_dict(r, skip=_REC_SKIP)
VIEW = ("scenarios.view_all", "scenarios.view_assigned")


def _get(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


@router.get("", response_model=ScenarioPage, summary="سجل السيناريوهات")
def list_scenarios(
    q: str | None = Query(None, max_length=200),
    operational_status_id: UUID | None = None, main_category_id: UUID | None = None,
    technology_id: UUID | None = None, engine_id: UUID | None = None, beneficiary_entity_id: UUID | None = None,
    data_status: str | None = Query(None, pattern="^(not_started|in_progress|pending_review|returned|approved)$"),
    year: int | None = Query(None, ge=1990, le=2100),
    status: str = Query("current", pattern="^(current|archived|all)$"),
    sort: str = Query("-updated_at", pattern="^-?(reference_no|name_ar|updated_at|created_at)$"),
    page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
    cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db),
):
    if status != "current" and not cu.has("scenarios.archive"):
        status = "current"
    items, total = svc.list_scenarios(
        db, cu, q=q, operational_status_id=operational_status_id, main_category_id=main_category_id,
        technology_id=technology_id, engine_id=engine_id, beneficiary_entity_id=beneficiary_entity_id,
        data_status=data_status, year=year, status=status, sort=sort, page=page, page_size=page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201, summary="إضافة سيناريو")
def create(data: BasicCreate, request: Request, cu: CurrentUser = Depends(require_permission("scenarios.create")),
           db: Session = Depends(get_db)):
    s = svc.create_scenario(db, data, cu, client_ip(request))
    return {"id": str(s.id), "reference_no": s.reference_no}


@router.get("/{scenario_id}", summary="بطاقة السيناريو")
def card(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.build_card(db, _get(db, cu, scenario_id), cu)


@router.put("/{scenario_id}/basic", summary="حفظ تبويب البيانات الأساسية")
def save_basic(scenario_id: UUID, data: BasicUpdate, request: Request,
               cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = svc.update_basic(db, _get(db, cu, scenario_id), data, cu, client_ip(request))
    return svc.build_card(db, s, cu)


def _section_route(section: str, schema, title: str):
    def handler(scenario_id: UUID, data: schema, request: Request,  # type: ignore[valid-type]
                cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
        s = _get(db, cu, scenario_id)
        svc.save_section(db, s, section, data, cu, client_ip(request))
        return svc.build_card(db, s, cu)
    handler.__name__ = f"save_{section}"
    router.put(f"/{{scenario_id}}/{section}", summary=title)(handler)


_section_route("administrative", AdministrativeIn, "حفظ تبويب البيانات الإدارية")
_section_route("training", TrainingIn, "حفظ تبويب البيانات التدريبية")
_section_route("design", DesignIn, "حفظ تبويب التصميم والمحتوى")
_section_route("technical", TechnicalIn, "حفظ تبويب البيانات الفنية")
_section_route("usage", UsageProfileIn, "حفظ ملف الاستخدام")
_section_route("results", ResultsIn, "حفظ تبويب النتائج التدريبية")


@router.post("/{scenario_id}/archive", summary="أرشفة سيناريو")
def archive(scenario_id: UUID, data: VersionOnly, request: Request,
            cu: CurrentUser = Depends(require_permission("scenarios.archive")), db: Session = Depends(get_db)):
    s = svc.archive(db, _get(db, cu, scenario_id), data.version, cu, client_ip(request))
    return {"id": str(s.id), "archived_at": s.archived_at.isoformat(), "version": s.version}


@router.post("/{scenario_id}/restore", summary="استعادة سيناريو")
def restore(scenario_id: UUID, data: VersionOnly, request: Request,
            cu: CurrentUser = Depends(require_permission("scenarios.archive")), db: Session = Depends(get_db)):
    s = svc.restore(db, _get(db, cu, scenario_id), data.version, cu, client_ip(request))
    return {"id": str(s.id), "archived_at": None, "version": s.version}


# ---------------- usage records ----------------
def _child(db: Session, model, scenario_id, child_id):
    obj = db.get(model, child_id)
    if obj is None or obj.scenario_id != scenario_id or obj.archived_at is not None:
        raise NotFound("السجل غير موجود.")
    return obj


@router.post("/{scenario_id}/usage-records", status_code=201, summary="إضافة سجل استخدام")
def add_usage(scenario_id: UUID, data: UsageRecordIn, request: Request,
              cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    r = svc.add_usage_record(db, s, data, cu, client_ip(request))
    return {"record": _rec(r), "summary": svc.usage_summary(db, s.id)}


@router.put("/{scenario_id}/usage-records/{record_id}", summary="تعديل سجل استخدام")
def edit_usage(scenario_id: UUID, record_id: UUID, data: UsageRecordUpdate, request: Request,
               cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    r = svc.update_usage_record(db, s, _child(db, ScenarioUsageRecord, s.id, record_id), data, cu, client_ip(request))
    return {"record": _rec(r), "summary": svc.usage_summary(db, s.id)}


@router.post("/{scenario_id}/usage-records/{record_id}/archive", summary="حذف (أرشفة) سجل استخدام")
def archive_usage(scenario_id: UUID, record_id: UUID, data: VersionOnly, request: Request,
                  cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.archive_child(db, s, _child(db, ScenarioUsageRecord, s.id, record_id), data.version, "usage_record", "usage",
                      cu, client_ip(request))
    return {"summary": svc.usage_summary(db, s.id)}


# ---------------- impact records ----------------
@router.post("/{scenario_id}/impact-records", status_code=201, summary="إضافة مخرج أو نتيجة أو أثر")
def add_impact(scenario_id: UUID, data: ImpactIn, request: Request,
               cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    r = svc.add_impact(db, _get(db, cu, scenario_id), data, cu, client_ip(request))
    return _rec(r)


@router.put("/{scenario_id}/impact-records/{record_id}", summary="تعديل سجل أثر")
def edit_impact(scenario_id: UUID, record_id: UUID, data: ImpactUpdate, request: Request,
                cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _rec(svc.update_impact(db, s, _child(db, ScenarioImpactRecord, s.id, record_id), data, cu,
                                      client_ip(request)))


@router.post("/{scenario_id}/impact-records/{record_id}/archive", summary="حذف (أرشفة) سجل أثر")
def archive_impact(scenario_id: UUID, record_id: UUID, data: VersionOnly, request: Request,
                   cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.archive_child(db, s, _child(db, ScenarioImpactRecord, s.id, record_id), data.version, "impact_record",
                      "results", cu, client_ip(request))
    return {"ok": True}
