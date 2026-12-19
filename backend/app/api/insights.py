"""Dashboard, KPIs and reports (phase 5)."""
from datetime import date
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.identity import User
from app.models.organization import ReferenceData
from app.schemas.insights import KpiDefinitionIn, KpiRecordIn
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import analytics, customization, dashboard, kpis, performance, pipeline, reports

router = APIRouter(tags=["لوحة المعلومات والمؤشرات والتقارير"])


def filters(date_from: date | None = None, date_to: date | None = None, category_id: UUID | None = None,
            status_id: UUID | None = None, beneficiary_id: UUID | None = None, technology_id: UUID | None = None,
            priority_id: UUID | None = None, assignee_id: UUID | None = None,
            data_status: str | None = Query(None, pattern="^(not_started|in_progress|pending_review|returned|approved)$"),
            scenario_id: UUID | None = None,
            stage: str | None = Query(None, pattern="^(new_request|under_study|approved_for_execution|in_development|acceptance|in_service|rejected|deferred|cancelled)$"),
            requesting_id: UUID | None = None, request_priority_id: UUID | None = None) -> dict:
    return {k: v for k, v in locals().items() if v is not None}


# ------------------------------------------------------------------ dashboard
@router.get("/dashboard", summary="بطاقات ورسوم لوحة المعلومات من البيانات الفعلية")
def get_dashboard(f: dict = Depends(filters), cu: CurrentUser = Depends(require_permission("dashboard.view")),
                  db: Session = Depends(get_db)):
    ui, _ = customization.get_ui(db)
    demo, _ = customization.get_demo(db)
    out = {"layout": {"cards": ui["cards"], "charts": ui["charts"], "headings": ui["headings"]},
           "icons": {k: i for k, _, i in dashboard.CARDS},
           "scope": "all" if cu.has("scenarios.view_all") else "assigned",
           "as_of": analytics.today().isoformat(), "demo_mode": demo["enabled"]}
    if demo["enabled"]:
        # Demo display mode: manual numbers from demo_dashboard_settings only, never mixed with real data.
        out.update(customization.demo_dashboard(db), count=None, avg_completeness=None)
    else:
        out.update(dashboard.compute(db, cu, f))
        # 2.0.0: request pipeline across processes 1-3 (live data; not affected by the registry filters)
        out["pipeline"] = pipeline.dashboard(db, cu)
    return out


@router.get("/dashboard/pipeline", summary="خط الطلبات: المراحل، بانتظار القرار، المراحل المتأخرة، طلبات التعديل المفتوحة")
def get_pipeline(cu: CurrentUser = Depends(require_permission("dashboard.view")), db: Session = Depends(get_db)):
    return {"as_of": analytics.today().isoformat(), "scope": "all" if cu.has("scenarios.view_all") else "assigned",
            **pipeline.dashboard(db, cu, limit=100)}


@router.get("/dashboard/filter-options", summary="خيارات فلاتر لوحة المعلومات والتقارير")
def filter_options(cu: CurrentUser = Depends(require_permission("dashboard.view", "reports.view")),
                   db: Session = Depends(get_db)):
    def refs(cat):
        return [{"id": str(r.id), "name": r.name_ar, "active": r.is_active} for r in db.scalars(
            select(ReferenceData).where(ReferenceData.category == cat, ReferenceData.archived_at.is_(None))
            .order_by(ReferenceData.sort_order, ReferenceData.name_ar))]
    users = []
    if cu.has("scenarios.view_all"):
        users = [{"id": str(u.id), "name": u.full_name} for u in db.scalars(
            select(User).where(User.archived_at.is_(None)).order_by(User.full_name))]
    return {"categories": refs("scenario_category"), "statuses": refs("operational_status"),
            "beneficiaries": refs("entity"), "technologies": refs("technology"), "priorities": refs("priority"),
            "assignees": users, "stages": [{"id": k, "name": v} for k, v in pipeline.STAGE_AR.items()],
            "data_statuses": [{"id": k, "name": v} for k, v in analytics.DATA_STATUS_AR.items()]}


# ------------------------------------------------------------------ KPIs
@router.get("/kpis", summary="مؤشرات الأداء محسوبة من قاعدة البيانات")
def kpi_overview(cu: CurrentUser = Depends(require_permission("kpis.view")), db: Session = Depends(get_db)):
    return kpis.overview(db, cu)


@router.get("/kpis/{kpi_id}/history", summary="سجل قياسات المؤشر حسب الفترات")
def kpi_history(kpi_id: UUID, cu: CurrentUser = Depends(require_permission("kpis.view")), db: Session = Depends(get_db)):
    k = kpis.get_kpi(db, kpi_id)
    return {"kpi_id": str(k.id), "name_ar": k.name_ar, "items": kpis.history(db, k)}


@router.get("/kpis/{kpi_id}/scenarios", summary="السيناريوهات المحتسبة في المؤشر (2.1.0)")
def kpi_scenarios(kpi_id: UUID, cu: CurrentUser = Depends(require_permission("kpis.view")),
                  db: Session = Depends(get_db)):
    k = kpis.get_kpi(db, kpi_id)
    return kpis.breakdown(db, cu, k)


@router.put("/kpis/{kpi_id}", summary="تعديل بيانات تعريف المؤشر (لا يغير النتيجة المحسوبة)")
def kpi_update(kpi_id: UUID, data: KpiDefinitionIn, request: Request,
               cu: CurrentUser = Depends(require_permission("kpis.manage")), db: Session = Depends(get_db)):
    k = kpis.update_definition(db, kpis.get_kpi(db, kpi_id), data, cu, client_ip(request))
    return {"id": str(k.id), "version": k.version}


@router.post("/kpis/records", status_code=201, summary="حفظ قياس فترة من القيم المحسوبة")
def kpi_record(data: KpiRecordIn, request: Request, cu: CurrentUser = Depends(require_permission("kpis.manage")),
               db: Session = Depends(get_db)):
    return {"saved": kpis.record_period(db, data, cu, client_ip(request))}


# ------------------------------------------------------------------ performance report (2.1.0)
@router.get("/performance", summary="تقرير الأداء لفترة")
def performance_report(date_from: date | None = None, date_to: date | None = None,
                       cu: CurrentUser = Depends(require_permission("reports.view")), db: Session = Depends(get_db)):
    return performance.build(db, cu, date_from, date_to)


# ------------------------------------------------------------------ reports
@router.get("/reports", summary="قائمة التقارير")
def report_list(cu: CurrentUser = Depends(require_permission("reports.view")), db: Session = Depends(get_db)):
    return {"items": reports.catalog(cu), "can_export": cu.has("reports.export")}


@router.get("/reports/{code}", summary="عرض تقرير")
def report_view(code: str, f: dict = Depends(filters), cu: CurrentUser = Depends(require_permission("reports.view")),
                db: Session = Depends(get_db)):
    return reports.build(db, cu, code, f)


@router.get("/reports/{code}/export", summary="تصدير تقرير Excel أو CSV")
def report_export(code: str, request: Request, fmt: str = Query("xlsx", pattern="^(xlsx|csv)$"),
                  f: dict = Depends(filters), cu: CurrentUser = Depends(require_permission("reports.export")),
                  db: Session = Depends(get_db)):
    data, mime, name = reports.export(db, cu, code, f, fmt, client_ip(request))
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}", "Cache-Control": "private, no-store"})


@router.post("/reports/{code}/print-log", status_code=204, summary="تسجيل طباعة التقرير في سجل التدقيق")
def report_print(code: str, request: Request, cu: CurrentUser = Depends(require_permission("reports.export")),
                 db: Session = Depends(get_db)):
    reports.log_print(db, cu, code, client_ip(request))
    return Response(status_code=204)


# ------------------------------------------------------------------ 2.0.0: my calendar (read-only)
@router.get("/calendar", summary="تقويمي: المواعيد المرتبطة بالسيناريوهات التي يطلع عليها المستخدم")
def my_calendar(date_from: date | None = Query(None), date_to: date | None = Query(None), mine: bool = Query(False),
                cu: CurrentUser = Depends(require_permission("dashboard.view")), db: Session = Depends(get_db)):
    from app.services import calendar
    return calendar.items(db, cu, date_from, date_to, mine)
