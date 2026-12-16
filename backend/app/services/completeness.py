"""Data completeness and verification.

completeness % = required fields answered / required applicable fields × 100
  - answered     : a value is present (False counts as an answer for yes/no questions), or the field is
                   flagged "not available" (the question was addressed).
  - not applicable fields (flagged by a user, or by rule) are excluded from the denominator.
verification % = required fields that hold a real value AND belong to a section verified by a reviewer
                 / required applicable fields × 100. "Not available" never counts as verified data.
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.scenario import (
    Attachment, Scenario, ScenarioAdministrative, ScenarioCourse, ScenarioDesign, ScenarioDevice,
    ScenarioImpactRecord, ScenarioObjective, ScenarioResults, ScenarioSkill, ScenarioTechnical, ScenarioTraining,
    ScenarioUsageProfile, ScenarioUsageRecord,
)
from app.models.workflow import ScenarioFieldFlag, SectionVerification

SECTION_LABELS = {
    "basic": "البيانات الأساسية", "administrative": "البيانات الإدارية", "training": "البيانات التدريبية",
    "design": "التصميم والمحتوى", "technical": "البيانات الفنية", "usage": "الاستخدام والتشغيل",
    "results": "النتائج والأثر", "attachments": "المرفقات", "review": "مراجعة جودة البيانات",
}

# section -> [(field, Arabic label)]. Fields ending in "[]" are lists/records counted as answered when non-empty.
REQUIRED: dict[str, list[tuple[str, str]]] = {
    "basic": [
        ("name_ar", "اسم السيناريو بالعربية"), ("name_en", "اسم السيناريو بالإنجليزية"), ("description", "وصف السيناريو"),
        ("main_category_id", "التصنيف الرئيسي"), ("training_type_id", "نوع التدريب"),
        ("simulation_type_id", "نوع المحاكاة"), ("operational_status_id", "الحالة التشغيلية"),
        ("created_on", "تاريخ الإنشاء"), ("dev_start_date", "تاريخ بدء التطوير"),
        ("dev_end_date", "تاريخ الانتهاء من التطوير"), ("first_run_date", "تاريخ أول تشغيل"),
        ("keywords", "الكلمات المفتاحية"), ("cover[]", "الصورة التعريفية"),
    ],
    "administrative": [
        ("requesting_entity_id", "الجهة الطالبة"), ("beneficiary_entity_id", "الجهة المستفيدة"),
        ("sector_id", "القطاع"), ("department_id", "الإدارة"), ("section_id", "القسم"),
        ("owner_name", "مالك السيناريو"), ("responsible_name", "المسؤول عن السيناريو"),
        ("developer_entity", "الجهة المطورة"), ("development_type", "نوع التطوير"),
        ("estimated_cost", "التكلفة التقديرية"), ("ip_status", "حالة الملكية الفكرية"),
    ],
    "training": [
        ("training_need", "الحاجة التدريبية"), ("problem_addressed", "المشكلة التي يعالجها"),
        ("required_performance", "الأداء المطلوب"), ("target_group_id", "الفئة المستهدفة"),
        ("objectives[]", "الأهداف التدريبية"), ("skills[]", "المهارات المستهدفة"), ("courses[]", "الدورات المرتبطة"),
        ("duration_hours", "مدة التدريب"), ("trainees_per_session", "عدد المتدربين في الجلسة"),
        ("delivery_method", "طريقة التنفيذ"), ("has_trainer_guide", "دليل المدرب"),
        ("has_trainee_guide", "دليل المتدرب"), ("has_approved_reference", "المرجع المعتمد"),
        ("has_sop", "إجراء العمل القياسي"),
    ],
    "design": [
        ("has_id_document", "وثيقة التصميم التعليمي"), ("has_tna_document", "وثيقة تحليل الاحتياج"),
        ("has_measurable_objectives", "قابلية قياس الأهداف"), ("has_storyboard", "اللوحة القصصية"),
        ("scenes_count", "عدد المشاهد"), ("interactivity_level", "مستوى التفاعل"), ("has_feedback", "التغذية الراجعة"),
        ("has_scoring", "نظام النقاط"), ("has_success_criteria", "معايير النجاح"),
    ],
    "technical": [
        ("technology_id", "التقنية"), ("engine_id", "محرك التطوير"), ("scenario_version", "إصدار السيناريو"),
        ("supported_os", "أنظمة التشغيل المدعومة"), ("devices[]", "الأجهزة المستخدمة"),
        ("devices_available", "عدد الأجهزة المتاحة"), ("works_offline", "العمل دون اتصال"),
        ("supports_arabic", "دعم العربية"), ("has_source_files", "توفر الملفات المصدرية"),
        ("source_location", "مكان حفظ الملفات المصدرية"), ("has_technical_docs", "التوثيق الفني"),
        ("has_operation_manual", "دليل التشغيل"), ("license_status", "حالة الترخيص"),
        ("support_status", "حالة الدعم الفني"), ("backup_status", "حالة النسخ الاحتياطي"),
    ],
    "usage": [
        ("usage_records[]", "سجلات الاستخدام"), ("run_locations", "أماكن التشغيل"),
        ("has_run_schedule", "جدول التشغيل"),
    ],
    "results": [
        ("has_assessment", "وجود تقييم للمتدربين"), ("assessment_tool_type", "نوع أداة التقييم"),
        ("has_pre_test", "الاختبار القبلي"), ("has_post_test", "الاختبار البعدي"), ("pass_rate", "نسبة النجاح"),
        ("trainee_satisfaction", "رضا المتدربين"), ("data_source", "مصدر البيانات"),
        ("measurement_date", "تاريخ القياس"), ("impact_records[]", "سجلات المخرجات والنتائج والأثر"),
    ],
}
SECTIONS = list(REQUIRED)
FIELD_LABELS = {(s, f): label for s, fields in REQUIRED.items() for f, label in fields}

_MODELS = {"administrative": ScenarioAdministrative, "training": ScenarioTraining, "design": ScenarioDesign,
           "technical": ScenarioTechnical, "usage": ScenarioUsageProfile, "results": ScenarioResults}
_LISTS = {"objectives[]": ScenarioObjective, "skills[]": ScenarioSkill, "courses[]": ScenarioCourse,
          "devices[]": ScenarioDevice}


def _auto_not_applicable(values: dict) -> set[tuple[str, str]]:
    """Rule-based applicability (documented): fields that cannot apply given other answers."""
    out = set()
    if values.get(("technical", "has_source_files")) is False:
        out.add(("technical", "source_location"))
    if values.get(("results", "has_assessment")) is False:
        out |= {("results", "assessment_tool_type"), ("results", "pass_rate")}
    return out


def _has_value(v) -> bool:
    if v is None:
        return False
    if isinstance(v, str):
        return bool(v.strip())
    return True


def compute(db: Session, s: Scenario) -> dict:
    values: dict[tuple[str, str], object] = {}
    for f, _ in REQUIRED["basic"]:
        if not f.endswith("[]"):
            values[("basic", f)] = getattr(s, f)
    values[("basic", "cover[]")] = db.scalar(select(func.count()).select_from(Attachment).where(
        Attachment.scenario_id == s.id, Attachment.is_cover.is_(True), Attachment.archived_at.is_(None))) or None
    for section, model in _MODELS.items():
        row = db.get(model, s.id)
        for f, _ in REQUIRED[section]:
            if not f.endswith("[]"):
                values[(section, f)] = getattr(row, f) if row else None
    for (section, f) in [(sec, f) for sec, fs in REQUIRED.items() for f, _ in fs if f in _LISTS]:
        m = _LISTS[f]
        values[(section, f)] = db.scalar(select(func.count()).select_from(m).where(m.scenario_id == s.id)) or None
    values[("usage", "usage_records[]")] = db.scalar(select(func.count()).select_from(ScenarioUsageRecord).where(
        ScenarioUsageRecord.scenario_id == s.id, ScenarioUsageRecord.archived_at.is_(None))) or None
    values[("results", "impact_records[]")] = db.scalar(select(func.count()).select_from(ScenarioImpactRecord).where(
        ScenarioImpactRecord.scenario_id == s.id, ScenarioImpactRecord.archived_at.is_(None))) or None

    flags = {(f.section_code, f.field_name): f for f in db.scalars(
        select(ScenarioFieldFlag).where(ScenarioFieldFlag.scenario_id == s.id))}
    verified = {v.section_code: v for v in db.scalars(
        select(SectionVerification).where(SectionVerification.scenario_id == s.id))}
    auto_na = _auto_not_applicable(values)

    sections, missing, flagged = {}, [], []
    tot_app = tot_ans = tot_ver = 0
    for section, fields in REQUIRED.items():
        app = ans = ver = 0
        for f, label in fields:
            key = (section, f)
            flag = flags.get(key)
            has = _has_value(values.get(key))
            if key in auto_na and not has:
                flagged.append({"section": section, "field": f, "label": label, "flag": "not_applicable", "auto": True})
                continue
            if flag and flag.flag == "not_applicable" and not has:
                flagged.append({"section": section, "field": f, "label": label, "flag": "not_applicable",
                                "note": flag.note, "auto": False})
                continue
            app += 1
            if has:
                ans += 1
                if section in verified:
                    ver += 1
            elif flag and flag.flag == "not_available":
                ans += 1
                flagged.append({"section": section, "field": f, "label": label, "flag": "not_available",
                                "note": flag.note, "auto": False})
            else:
                missing.append({"section": section, "field": f.rstrip("[]"), "key": f, "label": label})
        sections[section] = {
            "label": SECTION_LABELS[section], "applicable": app, "answered": ans,
            "pct": round(ans * 100 / app) if app else None,
            "verified_pct": round(ver * 100 / app) if app else None,
            "verified_at": verified[section].verified_at.isoformat() if section in verified else None,
        }
        tot_app, tot_ans, tot_ver = tot_app + app, tot_ans + ans, tot_ver + ver
    return {
        "sections": sections,
        "overall_pct": round(tot_ans * 100 / tot_app) if tot_app else None,
        "verified_pct": round(tot_ver * 100 / tot_app) if tot_app else None,
        "applicable": tot_app, "answered": tot_ans,
        "missing": missing, "flagged": flagged,
    }


def section_pct(db: Session, s: Scenario, sections: list[str]) -> int | None:
    """Completeness of a subset of sections (used as an assignment's progress)."""
    c = compute(db, s)["sections"]
    app = sum(c[x]["applicable"] for x in sections if x in c)
    ans = sum(c[x]["answered"] for x in sections if x in c)
    return round(ans * 100 / app) if app else None
