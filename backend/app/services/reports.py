"""The 23 reports of section 23, plus the six process reports of 2.0.0 (services/reports_process.py).

Every report is built from live data through `analytics.dataset` (scenario reports) or the workflow /
improvement / KPI services, then rendered by the same engine to JSON (screen and print), Excel or CSV.
Each output carries the extraction time, the period and the filters used. Missing values stay None and
are shown as "غير متوفر", never as zero.
"""
import csv
import io
from datetime import datetime
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, NotFound
from app.models.base import utcnow
from app.models.organization import ReferenceData
from app.models.scenario import Scenario, ScenarioUsageRecord
from app.models.identity import User
from app.security.deps import CurrentUser
from app.services import access, analytics, audit, dashboard, improvements, kpis, pipeline, reports_process, workflow
from app.services.analytics import pct

NA = "غير متوفر"
YES, NO = "نعم", "لا"

# code -> (title, group, description)
CATALOG = [
    ("comprehensive", "التقرير الشامل للسيناريوهات الافتراضية", "عام", "جميع السيناريوهات مع أهم البيانات الأساسية والإدارية والفنية والتدريبية."),
    ("scenario_card", "تقرير بطاقة السيناريو", "عام", "جميع بيانات سيناريو واحد. يتطلب اختيار السيناريو."),
    ("current_state", "تقرير الوضع الراهن", "التقييم", "نتيجة التقييم المعتمد الحالي وتغطيته والتوصية لكل سيناريو."),
    ("missing_data", "تقرير البيانات الناقصة", "البيانات", "نسبة الاكتمال والحقول الناقصة لكل سيناريو."),
    ("active", "تقرير السيناريوهات الفعالة", "الحالة التشغيلية", "السيناريوهات ذات الحالة التشغيلية فعال."),
    ("inactive", "تقرير السيناريوهات غير الفعالة", "الحالة التشغيلية", "غير فعال، متوقف مؤقتا، خارج الخدمة."),
    ("needs_development", "تقرير السيناريوهات التي تحتاج إلى تطوير", "التقييم", "الحالة التشغيلية يحتاج إلى تحديث، أو توصية نهائية بالتحديث أو التطوير أو إعادة التطوير."),
    ("source_files", "تقرير الملفات المصدرية", "الفنية", "توفر الملفات المصدرية وموقع حفظها والمستودع والنسخ الاحتياطي."),
    ("technical_docs", "تقرير الوثائق الفنية", "الفنية", "الوثائق الفنية وأدلة التشغيل والصيانة."),
    ("courses", "تقرير الارتباط بالدورات التدريبية", "التدريبية", "الدورات المرتبطة بكل سيناريو."),
    ("objectives", "تقرير الأهداف التدريبية", "التدريبية", "الأهداف التدريبية وقابليتها للقياس."),
    ("technologies", "تقرير تقنيات التطوير", "الفنية", "التقنية والمحرك والإصدار والتراخيص."),
    ("devices", "تقرير الأجهزة ومتطلبات التشغيل", "الفنية", "الأجهزة ونظارات الواقع الافتراضي والمواصفات."),
    ("usage", "تقرير استخدام السيناريوهات", "الاستخدام", "سجلات الاستخدام في الفترة المحددة وإجمالياتها."),
    ("training_results", "تقرير نتائج التدريب", "النتائج", "أدوات التقييم ونتائج الاختبارات القبلية والبعدية والاجتياز."),
    ("results_impact", "تقرير النتائج والأثر", "النتائج", "سجلات المخرجات والنتائج والأثر الموثقة."),
    ("gaps_opportunities", "تقرير الفجوات وفرص التحسين", "التحسين", "فرص التحسين وفجواتها وحالة تنفيذها."),
    ("dev_priorities", "تقرير أولويات التطوير", "التحسين", "التوصية النهائية وأولوية التطوير لكل سيناريو."),
    ("assignments", "تقرير تكليفات الموظفين", "التكليفات", "جميع التكليفات وحالتها ونسبة إنجازها."),
    ("staff_progress", "تقرير الإنجاز حسب الموظف", "التكليفات", "عدد المهام المكتملة والمفتوحة والمتأخرة لكل موظف."),
    ("overdue_tasks", "تقرير المهام المتأخرة", "التكليفات", "التكليفات المفتوحة التي تجاوزت موعدها المستهدف."),
    ("kpis", "تقرير مؤشرات الأداء", "المؤشرات", "مؤشرات السجل الأربعة عشر ومؤشرات العمليات الستة بالبسط والمقام والمستهدف ونسبة التحقيق."),
    ("executive", "التقرير التنفيذي لرئيس القسم", "تنفيذي", "ملخص البطاقات والمؤشرات والأولويات والمهام المتأخرة."),
] + reports_process.CATALOG  # 2.0.0-b5: six process reports (request pipeline)
TITLES = {c: t for c, t, *_ in CATALOG}

FILTER_LABELS = {
    "date_from": "من تاريخ", "date_to": "إلى تاريخ", "category_id": "التصنيف", "status_id": "الحالة التشغيلية",
    "data_status": "حالة جمع البيانات", "beneficiary_id": "الجهة المستفيدة", "technology_id": "تقنية التطوير",
    "priority_id": "أولوية التطوير", "assignee_id": "الموظف المسؤول", "scenario_id": "السيناريو",
    "stage": "المرحلة", "requesting_id": "الجهة الطالبة", "request_priority_id": "أولوية الطلب",
}
REF_FILTERS = ("category_id", "status_id", "beneficiary_id", "technology_id", "priority_id", "requesting_id",
               "request_priority_id")


def catalog(cu: CurrentUser) -> list[dict]:
    return [{"code": c, "title": t, "group": g, "description": d, "process": c in reports_process.CODES}
            for c, t, g, d in CATALOG]


def _rec(r):
    c = r.get("recommendation")
    return improvements.RECOMMENDATION.get(c, c) if c else NA


def _yn(v):
    return NA if v is None else (YES if v else NO)


def _v(v):
    return NA if v in (None, "", []) else v


def _join(lst):
    return "، ".join(str(x) for x in lst) if lst else NA


def _p(v):
    return NA if v is None else f"{v}٪"


def _cols(*pairs):
    return [{"key": k, "label": lbl} for k, lbl in pairs]


BASE = (("reference_no", "الرقم المرجعي"), ("name_ar", "اسم السيناريو"))


def _scenario_rows(rows, fields):
    out = []
    for r in rows:
        d = {"reference_no": r["reference_no"], "name_ar": r["name_ar"]}
        for k, fn in fields.items():
            d[k] = fn(r)
        out.append(d)
    return out


# ------------------------------------------------------------------ builders
def _comprehensive(ctx):
    f = {"category": lambda r: _v(r["category"]), "training_type": lambda r: _v(r["training_type"]),
         "status": lambda r: _v(r["status"]), "data_status": lambda r: r["data_status_label"],
         "beneficiary": lambda r: _v(r["beneficiary"]), "technology": lambda r: _v(r["technology"]),
         "dev_year": lambda r: _v(r["dev_year"]), "courses": lambda r: _join(r["courses"]),
         "completeness": lambda r: _p(r["completeness"]), "eval": lambda r: _p(r["eval_score"]),
         "recommendation": lambda r: _rec(r)}
    cols = _cols(*BASE, ("category", "التصنيف"), ("training_type", "نوع التدريب"), ("status", "الحالة التشغيلية"),
                 ("data_status", "حالة جمع البيانات"), ("beneficiary", "الجهة المستفيدة"), ("technology", "التقنية"),
                 ("dev_year", "سنة التطوير"), ("courses", "الدورات المرتبطة"), ("completeness", "اكتمال البيانات"),
                 ("eval", "نتيجة التقييم"), ("recommendation", "التوصية"))
    rows = ctx["rows"]
    summary = [("عدد السيناريوهات", len(rows)),
               ("متوسط اكتمال البيانات", _p(round(sum(r["completeness"] for r in rows) / len(rows)) if rows else None))]
    return cols, _scenario_rows(rows, f), summary


CARD_FIELDS = [
    ("reference_no", "الرقم المرجعي"), ("name_ar", "اسم السيناريو بالعربية"), ("name_en", "اسم السيناريو بالإنجليزية"),
    ("category", "التصنيف الرئيسي"), ("sub_category", "التصنيف الفرعي"), ("training_type", "نوع التدريب"),
    ("status", "الحالة التشغيلية"), ("data_status_label", "حالة جمع البيانات"), ("dev_year", "سنة التطوير"),
    ("first_run_date", "تاريخ التشغيل الأول"), ("requesting", "الجهة الطالبة"), ("beneficiary", "الجهة المستفيدة"),
    ("owner_name", "مالك السيناريو"), ("development_type", "نوع التطوير"), ("developer_entity", "الجهة المطورة"),
    ("estimated_cost", "التكلفة التقديرية"), ("actual_cost", "التكلفة الفعلية"), ("target_group", "الفئة المستهدفة"),
    ("duration_hours", "مدة التدريب (ساعة)"), ("courses", "الدورات المرتبطة"), ("objectives", "الأهداف التدريبية"),
    ("has_measurable_objectives", "أهداف قابلة للقياس"), ("technology", "التقنية"), ("engine", "محرك التطوير"),
    ("engine_version", "إصدار المحرك"), ("supported_os", "نظام التشغيل"), ("devices", "الأجهزة"),
    ("headset_type", "نوع النظارات"), ("devices_available", "عدد الأجهزة المتوفرة"),
    ("has_source_files", "ملفات مصدرية"), ("source_location", "موقع حفظ الملفات المصدرية"),
    ("has_technical_docs", "وثائق فنية"), ("has_operation_manual", "دليل التشغيل"),
    ("has_maintenance_manual", "دليل الصيانة"), ("license_status", "حالة التراخيص"), ("backup_status", "النسخ الاحتياطي"),
    ("sessions_total", "إجمالي الجلسات"), ("trainees_total", "إجمالي المتدربين"), ("hours_total", "إجمالي الساعات"),
    ("last_used", "آخر استخدام"), ("has_assessment", "آلية تقييم المتدربين"), ("pre_test_avg", "متوسط القبلي"),
    ("post_test_avg", "متوسط البعدي"), ("pass_rate", "نسبة الاجتياز"), ("eval_score", "نتيجة التقييم (٪)"),
    ("eval_coverage", "تغطية التقييم (٪)"), ("next_review_date", "موعد المراجعة القادمة"),
    ("recommendation", "التوصية النهائية"), ("dev_priority", "أولوية التطوير"), ("open_opportunities", "فرص تحسين مفتوحة"),
    ("completeness", "اكتمال البيانات (٪)"), ("verified", "نسبة التحقق (٪)"), ("assignees", "المكلفون"),
    ("attachments", "عدد المرفقات"),
]


def _scenario_card(ctx):
    if not ctx["filters"].get("scenario_id"):
        raise AppError("اختر السيناريو لعرض تقرير البطاقة.", code="validation_error", status_code=422)
    rows = ctx["rows"]
    if not rows:
        raise NotFound("السيناريو غير موجود أو غير مصرح بالاطلاع عليه.")
    r = rows[0]
    out = []
    for k, lbl in CARD_FIELDS:
        v = _rec(r) if k == "recommendation" else r.get(k)
        if isinstance(v, bool):
            v = _yn(v)
        elif isinstance(v, list):
            v = _join(v)
        out.append({"field": lbl, "value": _v(v)})
    missing = r.get("missing") or []
    summary = [("السيناريو", f'{r["reference_no"]} – {r["name_ar"]}'), ("اكتمال البيانات", _p(r["completeness"])),
               ("عدد الحقول الناقصة", len(missing))]
    return _cols(("field", "الحقل"), ("value", "القيمة")), out, summary


def _current_state(ctx):
    rows = ctx["rows"]
    f = {"status": lambda r: _v(r["status"]), "eval_no": lambda r: _v(r["eval_no"]),
         "eval": lambda r: _p(r["eval_score"]), "coverage": lambda r: _p(r["eval_coverage"]),
         "approved": lambda r: _v(r["eval_approved_at"]), "next": lambda r: _v(r["next_review_date"]),
         "recommendation": lambda r: _rec(r), "priority": lambda r: _v(r["dev_priority"])}
    cols = _cols(*BASE, ("status", "الحالة التشغيلية"), ("eval_no", "رقم التقييم"), ("eval", "النتيجة"),
                 ("coverage", "تغطية التقييم"), ("approved", "تاريخ الاعتماد"), ("next", "المراجعة القادمة"),
                 ("recommendation", "التوصية"), ("priority", "الأولوية"))
    evaluated = [r for r in rows if r["eval_score"] is not None]
    summary = [("السيناريوهات", len(rows)), ("تم تقييمها", len(evaluated)),
               ("نسبة التقييم", _p(pct(len(evaluated), len(rows)))),
               ("متوسط النتيجة", _p(round(sum(r["eval_score"] for r in evaluated) / len(evaluated)) if evaluated else None))]
    return cols, _scenario_rows(rows, f), summary


def _missing(ctx):
    rows = sorted(ctx["rows"], key=lambda r: r["completeness"])
    f = {"data_status": lambda r: r["data_status_label"], "completeness": lambda r: _p(r["completeness"]),
         "verified": lambda r: _p(r["verified"]), "count": lambda r: len(r["missing"]),
         "missing": lambda r: _join(r["missing"][:25]) + (" …" if len(r["missing"]) > 25 else ""),
         "assignees": lambda r: _join(r["assignees"])}
    cols = _cols(*BASE, ("data_status", "حالة جمع البيانات"), ("completeness", "الاكتمال"), ("verified", "التحقق"),
                 ("count", "عدد النواقص"), ("missing", "الحقول الناقصة"), ("assignees", "المكلفون"))
    incomplete = [r for r in rows if r["completeness"] < 100]
    return cols, _scenario_rows(rows, f), [("السيناريوهات", len(rows)), ("غير مكتملة البيانات", len(incomplete))]


def _status_report(codes):
    def build(ctx):
        rows = [r for r in ctx["rows"] if r["status_code"] in codes]
        f = {"status": lambda r: _v(r["status"]), "beneficiary": lambda r: _v(r["beneficiary"]),
             "technology": lambda r: _v(r["technology"]), "sessions": lambda r: _v(r["sessions_total"]),
             "trainees": lambda r: _v(r["trainees_total"]), "last_used": lambda r: _v(r["last_used"]),
             "completeness": lambda r: _p(r["completeness"])}
        cols = _cols(*BASE, ("status", "الحالة التشغيلية"), ("beneficiary", "الجهة المستفيدة"), ("technology", "التقنية"),
                     ("sessions", "الجلسات"), ("trainees", "المتدربون"), ("last_used", "آخر استخدام"),
                     ("completeness", "الاكتمال"))
        return cols, _scenario_rows(rows, f), [("العدد", len(rows)), ("من إجمالي", len(ctx["rows"])),
                                               ("النسبة", _p(pct(len(rows), len(ctx["rows"]))))]
    return build


def needs_development(r) -> bool:
    """Same rule as the KPI "needs_development": status needs update, or a development recommendation."""
    return r["status_code"] == "needs_update" or r.get("recommendation") in analytics.NEEDS_DEV_RECS


def _needs_dev(ctx):
    rows = [r for r in ctx["rows"] if needs_development(r)]
    f = {"status": lambda r: _v(r["status"]), "recommendation": lambda r: _rec(r),
         "priority": lambda r: _v(r["dev_priority"]), "open": lambda r: r["open_opportunities"],
         "eval": lambda r: _p(r["eval_score"])}
    cols = _cols(*BASE, ("status", "الحالة التشغيلية"), ("recommendation", "التوصية"), ("priority", "الأولوية"),
                 ("open", "فرص مفتوحة"), ("eval", "نتيجة التقييم"))
    rows.sort(key=lambda r: (r["dev_priority_rank"] if r["dev_priority_rank"] is not None else 99, r["reference_no"]))
    return cols, _scenario_rows(rows, f), [("العدد", len(rows)), ("النسبة", _p(pct(len(rows), len(ctx["rows"]))))]


def _source_files(ctx):
    rows = ctx["rows"]
    f = {"has": lambda r: _yn(r["has_source_files"]), "location": lambda r: _v(r["source_location"]),
         "repo": lambda r: _yn(r["has_code_repository"]), "backup": lambda r: _v(r["backup_status"]),
         "developer": lambda r: _v(r["developer_entity"])}
    cols = _cols(*BASE, ("has", "ملفات مصدرية"), ("location", "موقع الحفظ المعتمد"), ("repo", "مستودع الشفرة"),
                 ("backup", "النسخ الاحتياطي"), ("developer", "الجهة المطورة"))
    have = sum(1 for r in rows if r["has_source_files"])
    unknown = sum(1 for r in rows if r["has_source_files"] is None)
    return cols, _scenario_rows(rows, f), [("تتوفر ملفاتها", have), ("غير متوفرة", len(rows) - have - unknown),
                                           ("لم تُسجل", unknown), ("النسبة", _p(pct(have, len(rows))))]


def _tech_docs(ctx):
    rows = ctx["rows"]
    f = {"docs": lambda r: _yn(r["has_technical_docs"]), "ops": lambda r: _yn(r["has_operation_manual"]),
         "maint": lambda r: _yn(r["has_maintenance_manual"]), "att": lambda r: r["attachments"]}
    cols = _cols(*BASE, ("docs", "الوثائق الفنية"), ("ops", "دليل التشغيل"), ("maint", "دليل الصيانة"),
                 ("att", "عدد المرفقات"))
    have = sum(1 for r in rows if r["has_technical_docs"])
    return cols, _scenario_rows(rows, f), [("تتوفر وثائقها", have), ("النسبة", _p(pct(have, len(rows))))]


def _courses(ctx):
    rows = ctx["rows"]
    f = {"count": lambda r: len(r["courses"]), "courses": lambda r: _join(r["courses"]),
         "target": lambda r: _v(r["target_group"]), "hours": lambda r: _v(r["duration_hours"])}
    cols = _cols(*BASE, ("count", "عدد الدورات"), ("courses", "الدورات المرتبطة"), ("target", "الفئة المستهدفة"),
                 ("hours", "مدة التدريب"))
    linked = sum(1 for r in rows if r["courses"])
    return cols, _scenario_rows(rows, f), [("مرتبطة بدورات", linked), ("النسبة", _p(pct(linked, len(rows))))]


def _objectives(ctx):
    rows = ctx["rows"]
    f = {"count": lambda r: len(r["objectives"]), "measurable": lambda r: _yn(r["has_measurable_objectives"]),
         "objectives": lambda r: _join(r["objectives"])}
    cols = _cols(*BASE, ("count", "عدد الأهداف"), ("measurable", "قابلة للقياس"), ("objectives", "الأهداف"))
    m = sum(1 for r in rows if r["has_measurable_objectives"])
    return cols, _scenario_rows(rows, f), [("بأهداف قابلة للقياس", m), ("النسبة", _p(pct(m, len(rows))))]


def _technologies(ctx):
    rows = ctx["rows"]
    f = {"tech": lambda r: _v(r["technology"]), "engine": lambda r: _v(r["engine"]),
         "ver": lambda r: _v(r["engine_version"]), "license": lambda r: _v(r["license_status"]),
         "dev": lambda r: _v(r["development_type"])}
    cols = _cols(*BASE, ("tech", "التقنية"), ("engine", "المحرك"), ("ver", "الإصدار"), ("license", "التراخيص"),
                 ("dev", "نوع التطوير"))
    summary = [(d["label"], d["value"]) for d in analytics.distribution(rows, "technology")]
    return cols, _scenario_rows(rows, f), summary


def _devices(ctx):
    rows = ctx["rows"]
    f = {"devices": lambda r: _join(r["devices"]), "headset": lambda r: _v(r["headset_type"]),
         "os": lambda r: _v(r["supported_os"]), "min": lambda r: _v(r["min_specs"]),
         "rec": lambda r: _v(r["recommended_specs"]), "count": lambda r: _v(r["devices_available"])}
    cols = _cols(*BASE, ("devices", "الأجهزة"), ("headset", "النظارات"), ("os", "نظام التشغيل"),
                 ("min", "الحد الأدنى للمواصفات"), ("rec", "المواصفات الموصى بها"), ("count", "الأجهزة المتوفرة"))
    return cols, _scenario_rows(rows, f), [("السيناريوهات", len(rows))]


def _usage(ctx):
    db, f = ctx["db"], ctx["filters"]
    ids = {r["id"]: r for r in ctx["rows"]}
    R = ScenarioUsageRecord
    q = select(R).where(R.archived_at.is_(None), R.scenario_id.in_(list(ids) or [None]))
    if f.get("date_from"):
        q = q.where(R.period_end >= f["date_from"])
    if f.get("date_to"):
        q = q.where(R.period_start <= f["date_to"])
    out, tot = [], {"s": 0, "t": 0, "h": 0.0}
    for u in db.scalars(q.order_by(R.period_start)):
        r = ids[str(u.scenario_id)] if str(u.scenario_id) in ids else ids.get(u.scenario_id)
        out.append({"reference_no": r["reference_no"], "name_ar": r["name_ar"],
                    "period": f"{u.period_start} – {u.period_end}", "sessions": _v(u.sessions_count),
                    "trainees": _v(u.trainees_count), "trainers": _v(u.trainers_count),
                    "hours": _v(float(u.training_hours) if u.training_hours is not None else None),
                    "location": _v(u.location)})
        tot["s"] += u.sessions_count or 0
        tot["t"] += u.trainees_count or 0
        tot["h"] += float(u.training_hours or 0)
    cols = _cols(*BASE, ("period", "الفترة"), ("sessions", "الجلسات"), ("trainees", "المتدربون"),
                 ("trainers", "المدربون"), ("hours", "الساعات"), ("location", "موقع التشغيل"))
    used = len({o["reference_no"] for o in out})
    return cols, out, [("سجلات الاستخدام", len(out)), ("سيناريوهات مستخدمة", used), ("إجمالي الجلسات", tot["s"]),
                       ("إجمالي المتدربين", tot["t"]), ("إجمالي الساعات", round(tot["h"], 1))]


def _training_results(ctx):
    rows = ctx["rows"]
    f = {"assess": lambda r: _yn(r["has_assessment"]), "tool": lambda r: _v(r["assessment_tool_type"]),
         "count": lambda r: _v(r["assessed_count"]), "pre": lambda r: _v(r["pre_test_avg"]),
         "post": lambda r: _v(r["post_test_avg"]), "pass": lambda r: _p(r["pass_rate"]),
         "obj": lambda r: _p(r["objectives_rate"]), "sat": lambda r: _v(r["trainee_satisfaction"])}
    cols = _cols(*BASE, ("assess", "آلية تقييم"), ("tool", "نوع الأداة"), ("count", "عدد المقيَّمين"),
                 ("pre", "متوسط القبلي"), ("post", "متوسط البعدي"), ("pass", "نسبة الاجتياز"),
                 ("obj", "تحقيق الأهداف"), ("sat", "رضا المتدربين"))
    measured = sum(1 for r in rows if r["results_measured"])
    return cols, _scenario_rows(rows, f), [("تتوفر أدوات تقييم", sum(1 for r in rows if r["has_assessment"])),
                                           ("تم قياس نتائجها", measured)]


def _results_impact(ctx):
    from app.models.scenario import ScenarioImpactRecord as I
    db = ctx["db"]
    ids = {r["id"]: r for r in ctx["rows"]}
    kinds = {"output": "مخرجات", "outcome": "نتيجة", "impact": "أثر"}
    out = []
    for i in db.scalars(select(I).where(I.archived_at.is_(None), I.scenario_id.in_(list(ids) or [None]))
                        .order_by(I.record_kind, I.measurement_date)):
        r = ids.get(str(i.scenario_id)) or ids.get(i.scenario_id)
        out.append({"reference_no": r["reference_no"], "name_ar": r["name_ar"],
                    "kind": kinds.get(i.record_kind, i.record_kind), "description": _v(i.description),
                    "evidence": _v(i.evidence), "source": _v(i.data_source),
                    "measured_on": _v(i.measurement_date), "sample": _v(i.sample_size)})
    cols = _cols(*BASE, ("kind", "النوع"), ("description", "الوصف"), ("evidence", "الأدلة"),
                 ("source", "مصدر البيانات"), ("measured_on", "تاريخ القياس"), ("sample", "حجم العينة"))
    from collections import Counter
    c = Counter(o["kind"] for o in out)
    return cols, out, [(k, c.get(k, 0)) for k in kinds.values()]


def _gaps(ctx):
    vis = {r["id"] for r in ctx["rows"]}
    data = improvements.list_opportunities(ctx["db"], ctx["cu"], page=1, page_size=100000)
    out = []
    for o in data["items"]:
        if o["scenario_id"] not in vis:
            continue
        out.append({"reference_no": o["reference_no"], "name_ar": o["scenario_name"],
                    "gap_type": _v(o.get("gap_type")), "severity": _v(o.get("gap_severity")),
                    "opportunity": o.get("opportunity"), "action": _v(o.get("proposed_action")),
                    "priority": _v(o.get("priority")), "owner": _v(o.get("responsible")),
                    "target": _v(o.get("target_date")), "status": _v(o.get("status_label")),
                    "outcome": _v(o.get("outcome"))})
    cols = _cols(*BASE, ("gap_type", "نوع الفجوة"), ("severity", "الخطورة"), ("opportunity", "فرصة التحسين"),
                 ("action", "الإجراء المقترح"), ("priority", "الأولوية"), ("owner", "المسؤول"),
                 ("target", "التاريخ المستهدف"), ("status", "الحالة"), ("outcome", "نتائج التنفيذ"))
    open_n = sum(1 for o in data["items"] if o["scenario_id"] in vis and o.get("status") in improvements.OPEN_STATUSES)
    return cols, out, [("فرص التحسين", len(out)), ("المفتوحة", open_n)]


def _dev_priorities(ctx):
    rows = [r for r in ctx["rows"] if r["recommendation"] or r["dev_priority"]]
    rows.sort(key=lambda r: (r["dev_priority_rank"] if r["dev_priority_rank"] is not None else 99, r["reference_no"]))
    f = {"priority": lambda r: _v(r["dev_priority"]), "recommendation": lambda r: _rec(r),
         "eval": lambda r: _p(r["eval_score"]), "open": lambda r: r["open_opportunities"],
         "status": lambda r: _v(r["status"])}
    cols = _cols(*BASE, ("priority", "الأولوية"), ("recommendation", "التوصية"), ("eval", "نتيجة التقييم"),
                 ("open", "فرص مفتوحة"), ("status", "الحالة التشغيلية"))
    summary = [(d["label"], d["value"]) for d in analytics.distribution(rows, "dev_priority")]
    return cols, _scenario_rows(rows, f), summary


A_STATUS = {"new": "جديدة", "in_progress": "قيد التنفيذ", "submitted": "مرسلة للمراجعة", "returned": "معادة",
            "completed": "مكتملة", "cancelled": "ملغاة"}
A_PRIORITY = {"urgent": "عاجلة", "high": "مرتفعة", "medium": "متوسطة", "low": "منخفضة"}


def _assignment_rows(ctx, view=None):
    if not ctx["cu"].has("assignments.view_all", "assignments.manage"):
        items, _ = workflow.list_assignments(ctx["db"], assignee_id=ctx["cu"].id, view=view, page_size=100000)
    else:
        items, _ = workflow.list_assignments(ctx["db"], view=view, page_size=100000,
                                             assignee_id=ctx["filters"].get("assignee_id"))
    vis = {r["id"] for r in ctx["rows"]}
    f = ctx["filters"]
    out = []
    for a in items:
        if a["scenario_id"] not in vis:
            continue
        if f.get("date_from") and a["assigned_on"] < str(f["date_from"]):
            continue
        if f.get("date_to") and a["assigned_on"] > str(f["date_to"]):
            continue
        out.append(a)
    return out


ASG_COLS = _cols(("assignment_no", "رقم التكليف"), ("reference_no", "الرقم المرجعي"), ("name_ar", "السيناريو"),
                 ("assignee", "الموظف"), ("assigned_on", "تاريخ التكليف"), ("due", "الموعد المستهدف"),
                 ("priority", "الأولوية"), ("status", "الحالة"), ("progress", "الإنجاز"))


def _asg_out(a):
    return {"assignment_no": a["assignment_no"], "reference_no": a["scenario_reference_no"],
            "name_ar": a["scenario_name"], "assignee": a["assignee_name"], "assigned_on": a["assigned_on"],
            "due": _v(a["due_date"]), "priority": A_PRIORITY.get(a["priority"], a["priority"]),
            "status": A_STATUS.get(a["status"], a["status"]), "progress": _p(a["progress"]),
            "days_late": (-a["days_left"]) if a["days_left"] is not None else None}


def _assignments(ctx):
    items = _assignment_rows(ctx)
    done = sum(1 for a in items if a["status"] == "completed")
    late = sum(1 for a in items if a["overdue"])
    return ASG_COLS, [_asg_out(a) for a in items], [("التكليفات", len(items)), ("المكتملة", done), ("المتأخرة", late),
                                                    ("نسبة الإنجاز", _p(pct(done, len([a for a in items if a["status"] != "cancelled"]))))]


def _staff(ctx):
    if not ctx["cu"].has("assignments.view_all", "assignments.manage"):
        raise AppError("هذا التقرير متاح لمن يتابع تكليفات الفريق.", code="forbidden", status_code=403)
    prog = workflow.team_progress(ctx["db"])
    a = ctx["filters"].get("assignee_id")
    out = [{"assignee": p["assignee_name"], "total": p["total"], "completed": p["completed"], "open": p["open"],
            "submitted": p["submitted"], "overdue": p["overdue"], "pct": _p(p["completion_pct"])}
           for p in prog if not a or p["assignee_id"] == str(a)]
    cols = _cols(("assignee", "الموظف"), ("total", "الإجمالي"), ("completed", "المكتملة"), ("open", "المفتوحة"),
                 ("submitted", "بانتظار المراجعة"), ("overdue", "المتأخرة"), ("pct", "نسبة الإنجاز"))
    return cols, out, [("الموظفون", len(out))]


def _overdue(ctx):
    items = _assignment_rows(ctx, view="overdue")
    rows = [_asg_out(a) for a in items]
    cols = ASG_COLS + _cols(("days_late", "أيام التأخير"))
    rows.sort(key=lambda r: -(r["days_late"] or 0))
    return cols, rows, [("المهام المتأخرة", len(rows))]


def _kpis(ctx):
    ov = kpis.overview(ctx["db"], ctx["cu"])
    out = []
    for k in ov["items"]:
        unit = "٪" if k["unit"] == "percent" else (" يوم" if k["unit"] == "days" else "")
        out.append({"name": k["name_ar"], "formula": k["formula"], "num": _v(k["numerator"]),
                    "den": _v(k["denominator"]),
                    "value": NA if k["value"] is None else f'{k["value"]}{unit}',
                    "target": NA if k["target"] is None else f'{k["target"]}{unit}',
                    "achievement": _p(k["achievement_pct"]), "owner": _v(k["owner"])})
    cols = _cols(("name", "المؤشر"), ("formula", "المعادلة"), ("num", "البسط"), ("den", "المقام"),
                 ("value", "النتيجة الفعلية"), ("target", "المستهدف"), ("achievement", "نسبة التحقيق"),
                 ("owner", "المسؤول"))
    measured = sum(1 for k in ov["items"] if k["value"] is not None)
    return cols, out, [("المؤشرات", len(out)), ("تم قياسها", measured),
                       ("نطاق الاحتساب", "جميع السيناريوهات" if ov["scope"] == "all" else "السيناريوهات المكلف بها")]


def _executive(ctx):
    dash = dashboard.compute(ctx["db"], ctx["cu"], ctx["filters"])
    titles = {k: t for k, t, _ in dashboard.CARDS}
    out = []
    for k, c in dash["cards"].items():
        v = c["value"]
        out.append({"section": "البطاقات", "item": titles.get(k, k),
                    "value": NA if v is None else (f"{v}٪" if c.get("unit") == "percent" or k == "inventory_pct" else v)})
    ov = kpis.overview(ctx["db"], ctx["cu"])
    for k in ov["items"]:
        unit = "٪" if k["unit"] == "percent" else (" يوم" if k["unit"] == "days" else "")
        out.append({"section": "مؤشرات الأداء", "item": k["name_ar"],
                    "value": NA if k["value"] is None else f'{k["value"]}{unit} (المستهدف {_v(k["target"])}{unit if k["target"] is not None else ""})'})
    for r in sorted([r for r in ctx["rows"] if r["dev_priority_rank"] is not None],
                    key=lambda r: r["dev_priority_rank"])[:10]:
        out.append({"section": "أعلى أولويات التطوير", "item": f'{r["reference_no"]} – {r["name_ar"]}',
                    "value": f'{r["dev_priority"]} / {_rec(r)}'})
    if ctx["cu"].has("assignments.view_all", "assignments.manage"):
        for a in _assignment_rows(ctx, view="overdue")[:10]:
            out.append({"section": "مهام متأخرة", "item": f'{a["assignment_no"]} – {a["scenario_name"]}',
                        "value": f'{a["assignee_name"]} (متأخرة {-a["days_left"]} يوم)'})
    cols = _cols(("section", "القسم"), ("item", "البند"), ("value", "القيمة"))
    return cols, out, [("عدد السيناريوهات", dash["count"]), ("متوسط اكتمال البيانات", _p(dash["avg_completeness"]))]


BUILDERS = {
    "comprehensive": _comprehensive, "scenario_card": _scenario_card, "current_state": _current_state,
    "missing_data": _missing, "active": _status_report(analytics.ACTIVE), "inactive": _status_report(analytics.INACTIVE),
    "needs_development": _needs_dev, "source_files": _source_files, "technical_docs": _tech_docs, "courses": _courses,
    "objectives": _objectives, "technologies": _technologies, "devices": _devices, "usage": _usage,
    "training_results": _training_results, "results_impact": _results_impact, "gaps_opportunities": _gaps,
    "dev_priorities": _dev_priorities, "assignments": _assignments, "staff_progress": _staff,
    "overdue_tasks": _overdue, "kpis": _kpis, "executive": _executive, **reports_process.BUILDERS,
}
assert set(BUILDERS) == set(TITLES) and len(BUILDERS) == 29


def _filter_labels(db: Session, f: dict) -> list[dict]:
    out = []
    refs = {}
    ids = [f[k] for k in REF_FILTERS if f.get(k)]
    if ids:
        refs = {str(r.id): r.name_ar for r in db.scalars(select(ReferenceData).where(ReferenceData.id.in_(ids)))}
    for k, v in f.items():
        if v in (None, ""):
            continue
        if k in REF_FILTERS:
            val = refs.get(str(v), str(v))
        elif k == "assignee_id":
            u = db.get(User, v)
            val = u.full_name if u else str(v)
        elif k == "scenario_id":
            s = db.get(Scenario, v)
            val = f"{s.reference_no} – {s.name_ar}" if s else str(v)
        elif k == "data_status":
            val = analytics.DATA_STATUS_AR.get(v, v)
        elif k == "stage":
            val = pipeline.STAGE_AR.get(v, v)
        else:
            val = str(v)
        out.append({"label": FILTER_LABELS.get(k, k), "value": val})
    return out


def build(db: Session, cu: CurrentUser, code: str, filters: dict) -> dict:
    if code not in BUILDERS:
        raise NotFound("التقرير غير موجود.")
    f = {k: v for k, v in filters.items() if v not in (None, "")}
    if f.get("scenario_id"):
        access.ensure_view(cu, db.get(Scenario, f["scenario_id"]))
    # process reports read services/pipeline (requests included) and do not need the registry dataset
    rows = [] if code in reports_process.CODES else analytics.dataset(db, cu, f)
    ctx = {"db": db, "cu": cu, "filters": f, "rows": rows}
    cols, out, summary = BUILDERS[code](ctx)
    tz = ZoneInfo(get_settings().display_timezone)
    now = utcnow().astimezone(tz)
    period = ("من " + str(f["date_from"]) if f.get("date_from") else "") + \
             (" إلى " + str(f["date_to"]) if f.get("date_to") else "")
    return {"code": code, "title": TITLES[code], "generated_at": now.strftime("%Y-%m-%d %H:%M"),
            "generated_by": cu.user.full_name, "period": period.strip() or "جميع الفترات",
            "filters": _filter_labels(db, f), "scope": "all" if cu.has("scenarios.view_all") else "assigned",
            "columns": cols, "rows": out, "summary": [{"label": a, "value": b} for a, b in summary],
            "count": len(out)}


def _cell(v):
    if v is None:
        return NA
    if isinstance(v, bool):
        return YES if v else NO
    return v


def _header_lines(rep: dict) -> list[list]:
    lines = [[rep["title"]], ["تاريخ الاستخراج", rep["generated_at"] + " (توقيت الإمارات)"],
             ["المستخرج", rep["generated_by"]], ["الفترة", rep["period"]],
             ["الفلاتر", "، ".join(f'{x["label"]}: {x["value"]}' for x in rep["filters"]) or "بدون فلاتر"],
             ["نطاق البيانات", "جميع السيناريوهات" if rep["scope"] == "all" else "السيناريوهات المكلف بها"]]
    for s in rep["summary"]:
        lines.append([s["label"], _cell(s["value"])])
    return lines


def to_csv(rep: dict) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    for line in _header_lines(rep):
        w.writerow(line)
    w.writerow([])
    w.writerow([c["label"] for c in rep["columns"]])
    for r in rep["rows"]:
        w.writerow([_cell(r.get(c["key"])) for c in rep["columns"]])
    return buf.getvalue().encode("utf-8-sig")


def to_xlsx(rep: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "التقرير"
    ws.sheet_view.rightToLeft = True
    bold = Font(bold=True)
    head_fill = PatternFill("solid", fgColor="102B46")
    for line in _header_lines(rep):
        ws.append(line)
        ws.cell(ws.max_row, 1).font = bold
    ws.cell(1, 1).font = Font(bold=True, size=14)
    ws.append([])
    ws.append([c["label"] for c in rep["columns"]])
    hr = ws.max_row
    for i in range(1, len(rep["columns"]) + 1):
        cell = ws.cell(hr, i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = head_fill
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rep["rows"]:
        ws.append([_cell(r.get(c["key"])) for c in rep["columns"]])
    for i, c in enumerate(rep["columns"], start=1):
        width = max([len(str(c["label"]))] + [len(str(_cell(r.get(c["key"])))) for r in rep["rows"][:300]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(12, width + 2), 60)
    ws.freeze_panes = ws.cell(hr + 1, 1)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export(db: Session, cu: CurrentUser, code: str, filters: dict, fmt: str, ip: str | None) -> tuple[bytes, str, str]:
    rep = build(db, cu, code, filters)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    if fmt == "csv":
        data, mime, ext = to_csv(rep), "text/csv; charset=utf-8", "csv"
    elif fmt == "xlsx":
        data, mime, ext = to_xlsx(rep), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
    else:
        raise AppError("صيغة غير مدعومة.", code="validation_error", status_code=422)
    audit.record(db, "export", user=cu.user, entity_type="report", entity_label=rep["title"], ip=ip,
                 note=f"{ext.upper()} – {rep['count']} صف – " + ("، ".join(f'{x["label"]}: {x["value"]}' for x in rep["filters"]) or "بدون فلاتر"))
    db.commit()
    return data, mime, f"mihwar-{code}-{stamp}.{ext}"


def log_print(db: Session, cu: CurrentUser, code: str, ip: str | None) -> None:
    if code not in TITLES:
        raise NotFound("التقرير غير موجود.")
    audit.record(db, "export", user=cu.user, entity_type="report", entity_label=TITLES[code], ip=ip, note="طباعة / PDF")
    db.commit()
