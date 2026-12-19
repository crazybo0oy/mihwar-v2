"""Scenario registry and scenario card (tabs 1–7)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, Forbidden, NotFound
from app.models.scenario import LIFECYCLE_STAGES, Scenario, ScenarioImpactRecord, ScenarioUsageRecord
from app.schemas.scenarios import (
    AdministrativeIn, BasicCreate, BasicUpdate, DesignIn, ImpactIn, ImpactUpdate, RequestIn, ResultsIn, ScenarioPage,
    StageActionIn, StageOverrideIn, TechnicalIn, TrainingIn, UsageProfileIn, UsageRecordIn, UsageRecordUpdate, VersionOnly,
)
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.security.catalog import ADMIN_ROLE
from app.services import access, dashboard, lifecycle, scenario_delete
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
    lifecycle_stage: str | None = Query(None, pattern=f"^({'|'.join(LIFECYCLE_STAGES)})$"),
    stage_group: str | None = Query(None, pattern="^(requests|pipeline|in_service)$"),
    origin: str | None = Query(None, pattern="^(request|inventory)$"),
    priority_id: UUID | None = None, requesting_entity_id: UUID | None = None,
    self_approved: bool | None = None,
    dash: str | None = Query(None, pattern="^(card|chart):[a-z_]{1,40}$"),
    dash_label: str | None = Query(None, max_length=200),
    dash_filters: str | None = Query(None, max_length=2000),
    cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db),
):
    if status != "current" and not cu.has("scenarios.archive"):
        status = "current"
    only_ids, dash_title = None, None
    if dash:  # 2.1.0: open the register with exactly the scenarios behind a dashboard figure
        kind, key = dash.split(":", 1)
        only_ids, dash_title = dashboard.drill_ids(db, cu, _dash_filters(dash_filters), kind, key, dash_label)
    items, total = svc.list_scenarios(
        db, cu, q=q, operational_status_id=operational_status_id, main_category_id=main_category_id,
        technology_id=technology_id, engine_id=engine_id, beneficiary_entity_id=beneficiary_entity_id,
        data_status=data_status, year=year, status=status, sort=sort, page=page, page_size=page_size,
        lifecycle_stage=lifecycle_stage, stage_group=stage_group, origin=origin, priority_id=priority_id,
        requesting_entity_id=requesting_entity_id, self_approved=self_approved, only_ids=only_ids)
    return {"items": items, "total": total, "page": page, "page_size": page_size, "dash_title": dash_title}


_DASH_UUID = ("category_id", "status_id", "beneficiary_id", "technology_id", "priority_id", "assignee_id")


def _dash_filters(raw: str | None) -> dict:
    """The dashboard's own filters, passed along as one query string; unknown or invalid values are ignored."""
    from datetime import date
    from urllib.parse import parse_qsl
    out = {}
    for k, v in parse_qsl(raw or ""):
        try:
            if k in ("date_from", "date_to"):
                out[k] = date.fromisoformat(v)
            elif k in _DASH_UUID:
                out[k] = UUID(v)
            elif k == "data_status" and v in ("not_started", "in_progress", "pending_review", "returned", "approved"):
                out[k] = v
        except ValueError:
            continue
    return out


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


class _DeleteIn(BaseModel):
    confirm_reference_no: str = Field(max_length=40)


@router.post("/{scenario_id}/delete", summary="حذف السيناريو نهائيا بكل بياناته – مدير النظام")
def delete_permanently(scenario_id: UUID, data: _DeleteIn, request: Request,
                       cu: CurrentUser = Depends(require_permission("scenarios.archive")), db: Session = Depends(get_db)):
    if ADMIN_ROLE not in cu.role_codes:
        raise Forbidden("الحذف النهائي لمدير النظام فقط.")
    s = db.get(Scenario, scenario_id)
    if s is None:
        raise NotFound("السيناريو غير موجود.")
    if data.confirm_reference_no.strip().upper() != s.reference_no.upper():
        raise AppError("الرقم المرجعي المكتوب لا يطابق رقم السيناريو.", code="confirm_mismatch")
    scenario_delete.delete_scenarios(db, [s.id], cu, client_ip(request), "حذف نهائي من بطاقة السيناريو")
    return {"deleted": 1}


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


# ---------------------------------------------------------------- 2.0.0 lifecycle: request & study, stage
@router.get("/{scenario_id}/request", summary="تبويب الطلب والدراسة ومرحلة السيناريو")
def get_request(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return lifecycle.card_block(db, _get(db, cu, scenario_id), cu)


@router.put("/{scenario_id}/request", summary="حفظ تبويب الطلب والدراسة")
def save_request(scenario_id: UUID, data: RequestIn, request: Request,
                 cu: CurrentUser = Depends(require_permission("requests.study")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    lifecycle.save_request(db, s, data, cu, client_ip(request))
    return svc.build_card(db, s, cu)


@router.post("/{scenario_id}/stage", summary="إجراء على مرحلة الطلب: بدء الدراسة، اعتماد، رفض، تأجيل، استئناف، إلغاء")
def stage_action(scenario_id: UUID, data: StageActionIn, request: Request,
                 cu: CurrentUser = Depends(require_permission("requests.study", "requests.approve")),
                 db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    lifecycle.transition(db, s, data.action, cu, client_ip(request), version=data.version, reason=data.reason,
                         priority_id=data.priority_id, self_approval_reason=data.self_approval_reason,
                         review_date=data.review_date)
    return svc.build_card(db, s, cu)


@router.post("/{scenario_id}/stage/override", summary="تعديل يدوي لمرحلة السيناريو (المدير، بسبب إلزامي)")
def stage_override(scenario_id: UUID, data: StageOverrideIn, request: Request,
                   cu: CurrentUser = Depends(require_permission("settings.manage")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    lifecycle.override(db, s, data.stage, data.reason, cu, client_ip(request))
    return svc.build_card(db, s, cu)


@router.get("/{scenario_id}/stage-history", summary="سجل مراحل السيناريو")
def stage_history(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                  db: Session = Depends(get_db)):
    return lifecycle.history(db, _get(db, cu, scenario_id))
