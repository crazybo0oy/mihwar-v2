"""Dashboard, KPIs and reports (phase 5)."""
import base64
import re
from datetime import date
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.models.identity import User
from app.models.organization import ReferenceData
from app.schemas.insights import KpiDefinitionIn, KpiRecordIn
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import analytics, audit, customization, dashboard, kpis, performance, pipeline, missing_sheet, reports, scenario_report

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


class PerformanceExportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date_from: date | None = None
    date_to: date | None = None
    # the page's charts as PNG data URLs, by chart key (at most 24, each under ~1.5 MB)
    charts: dict[str, str] = Field(default_factory=dict, max_length=24)


_CHART_KEY = re.compile(r"^[a-z_]{1,30}$")


@router.post("/performance/export", summary="تصدير تقرير الأداء إلى Word")
def performance_export(data: PerformanceExportIn, request: Request,
                       cu: CurrentUser = Depends(require_permission("reports.view")), db: Session = Depends(get_db)):
    charts: dict[str, bytes] = {}
    for key, url in data.charts.items():
        if not _CHART_KEY.match(key) or not url.startswith("data:image/png;base64,") or len(url) > 2_000_000:
            raise AppError("صورة رسم بياني غير صالحة.", code="bad_chart", status_code=422)
        try:
            raw = base64.b64decode(url.split(",", 1)[1], validate=True)
        except ValueError as e:
            raise AppError("صورة رسم بياني غير صالحة.", code="bad_chart", status_code=422) from e
        if not raw.startswith(performance.PNG):
            raise AppError("صورة رسم بياني غير صالحة.", code="bad_chart", status_code=422)
        charts[key] = raw
    d = performance.build(db, cu, data.date_from, data.date_to)
    content = performance.word(db, d, charts)
    audit.record(db, "export", user=cu.user, ip=client_ip(request), entity_type="report", entity_label=performance.TITLE,
                 note=f"تصدير تقرير الأداء (Word) – {performance.period_text(d)}")
    db.commit()
    name = f"Design-Section-Report-{d['as_of']}.docx"
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
                             "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


# ------------------------------------------------------------------ one scenario's performance report (2.1.0)
_SCEN_VIEW = ("scenarios.view_all", "scenarios.view_assigned")


@router.get("/scenarios/{scenario_id}/performance", summary="تقرير أداء السيناريو")
def scenario_performance(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*_SCEN_VIEW)),
                         db: Session = Depends(get_db)):
    d = scenario_report.build(db, cu, scenario_id)
    return d | {"parts": scenario_report.parts(d)}


@router.get("/scenarios/{scenario_id}/performance/export", summary="تصدير تقرير أداء السيناريو إلى Word")
def scenario_performance_export(scenario_id: UUID, request: Request,
                                cu: CurrentUser = Depends(require_permission(*_SCEN_VIEW)), db: Session = Depends(get_db)):
    from app.services import dossier_export
    d = scenario_report.build(db, cu, scenario_id)
    content = scenario_report.word(db, d)
    audit.record(db, "export", user=cu.user, ip=client_ip(request), entity_type="scenario", entity_id=scenario_id,
                 entity_label=d["scenario"]["ref"], note="تصدير تقرير أداء السيناريو (Word)")
    db.commit()
    name = dossier_export.file_name({"reference_no": d["scenario"]["ref"], "name_en": d["scenario"]["name_en"]},
                                    "Performance-Report")
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
                             "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


# ------------------------------------------------------------------ missing-items sheet (2.1.0)
class MissingSheetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[UUID] = Field(min_length=1, max_length=500)


@router.get("/missing-sheet/candidates", summary="السيناريوهات مع نسبة الاكتمال وعدد النواقص")
def missing_candidates(cu: CurrentUser = Depends(require_permission(*_SCEN_VIEW)), db: Session = Depends(get_db)):
    return {"items": missing_sheet.candidates(db, cu)}


@router.post("/missing-sheet", summary="ورقة النواقص للسيناريوهات المختارة")
def missing_build(data: MissingSheetIn, cu: CurrentUser = Depends(require_permission(*_SCEN_VIEW)),
                  db: Session = Depends(get_db)):
    return missing_sheet.build(db, cu, data.ids)


@router.post("/missing-sheet/export", summary="تصدير ورقة النواقص إلى Word")
def missing_export(data: MissingSheetIn, request: Request, cu: CurrentUser = Depends(require_permission(*_SCEN_VIEW)),
                   db: Session = Depends(get_db)):
    d = missing_sheet.build(db, cu, data.ids)
    content = missing_sheet.word(db, d)
    audit.record(db, "export", user=cu.user, ip=client_ip(request), entity_type="report", entity_label=missing_sheet.TITLE,
                 note=f"تصدير ورقة النواقص (Word) – {len(d['sheets'])} سيناريو")
    db.commit()
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote('Missing-Items-' + d['as_of'] + '.docx')}",
                             "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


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
