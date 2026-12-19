"""Key performance indicators (section 22): 14 registry KPIs + 6 process KPIs (2.0.0) computed from the database.

Values are never typed in. Each KPI shows numerator, denominator and the measurement period; when the
denominator is empty the value is None ("لم يتم القياس"). Administrators edit only the metadata
(baseline, target, owner, frequency, notes) and may record a measurement snapshot for a period.
"""
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models.identity import User
from app.models.insights import KpiDefinition, KpiRecord
from app.models.workflow import Assignment
from app.security.deps import CurrentUser
from app.models.base import utcnow
from app.services import analytics, audit

TYPE_AR = {"process": "عملية", "output": "مخرجات", "quality": "جودة", "outcome": "نتائج"}
UNIT_AR = {"percent": "نسبة مئوية", "days": "يوم", "count": "عدد"}
FREQ_AR = {"monthly": "شهري", "quarterly": "ربع سنوي", "semiannual": "نصف سنوي", "annual": "سنوي"}

# code, name, type, unit, direction, formula, source, default target
DEFINITIONS = [
    ("inventory_completion", "نسبة إنجاز حصر السيناريوهات", "process", "percent", "higher",
     "عدد السيناريوهات المعتمدة بياناتها ÷ إجمالي السيناريوهات المسجلة × 100", "سجل السيناريوهات ومسار الاعتماد", 100),
    ("data_completeness", "نسبة اكتمال بيانات السيناريوهات", "quality", "percent", "higher",
     "مجموع الحقول المطلوبة المستوفاة ÷ مجموع الحقول المطلوبة المنطبقة في جميع السيناريوهات × 100",
     "نسب الاكتمال في بطاقات السيناريوهات", 90),
    ("approved_share", "نسبة السيناريوهات المعتمدة", "process", "percent", "higher",
     "عدد السيناريوهات بحالة بيانات معتمد ÷ إجمالي السيناريوهات × 100", "مسار المراجعة والاعتماد", 100),
    ("active_share", "نسبة السيناريوهات الفعالة", "output", "percent", "higher",
     "عدد السيناريوهات بحالة تشغيلية فعال ÷ عدد السيناريوهات المحددة حالتها التشغيلية × 100",
     "البيانات الأساسية (الحالة التشغيلية)", 80),
    ("course_linked", "نسبة السيناريوهات المرتبطة بدورات تدريبية", "output", "percent", "higher",
     "عدد السيناريوهات المرتبطة بدورة واحدة على الأقل ÷ إجمالي السيناريوهات × 100", "البيانات التدريبية (الدورات)", 90),
    ("measurable_objectives", "نسبة السيناريوهات المرتبطة بأهداف تدريبية قابلة للقياس", "quality", "percent", "higher",
     "عدد السيناريوهات التي لها هدف قابل للقياس واحد على الأقل أو أجابت \"نعم\" عن وجود أهداف قابلة للقياس ÷ إجمالي السيناريوهات × 100",
     "البيانات التدريبية والتصميم التعليمي", 90),
    ("source_files", "نسبة السيناريوهات التي تتوفر لها ملفات مصدرية", "quality", "percent", "higher",
     "عدد السيناريوهات التي أجابت \"نعم\" عن توفر الملفات المصدرية ÷ عدد السيناريوهات التي أجابت عن السؤال × 100",
     "البيانات الفنية", 100),
    ("technical_docs", "نسبة السيناريوهات التي تتوفر لها وثائق فنية", "quality", "percent", "higher",
     "عدد السيناريوهات التي أجابت \"نعم\" عن توفر الوثائق الفنية ÷ عدد السيناريوهات التي أجابت عن السؤال × 100",
     "البيانات الفنية", 90),
    ("assessment_tools", "نسبة السيناريوهات التي تتوفر لها أدوات تقييم", "quality", "percent", "higher",
     "عدد السيناريوهات التي أجابت \"نعم\" عن وجود آلية تقييم للمتدربين ÷ عدد السيناريوهات التي أجابت عن السؤال × 100",
     "التقييم والنتائج والأثر", 80),
    ("results_measured", "نسبة السيناريوهات التي تم قياس نتائجها", "outcome", "percent", "higher",
     "عدد السيناريوهات التي لها نسبة اجتياز أو متوسط تقييم بعدي أو سجل نتيجة أو أثر موثق ÷ إجمالي السيناريوهات × 100",
     "التقييم والنتائج والأثر", 60),
    ("needs_development", "نسبة السيناريوهات التي تحتاج إلى تطوير", "outcome", "percent", "lower",
     "عدد السيناريوهات التي توصيتها النهائية تحديث أو تطوير أو إعادة تطوير، أو حالتها التشغيلية \"يحتاج إلى تحديث\" ÷ إجمالي السيناريوهات × 100",
     "التوصيات النهائية والحالة التشغيلية", 20),
    ("evaluated_share", "نسبة السيناريوهات التي تم تقييم وضعها الراهن", "process", "percent", "higher",
     "عدد السيناريوهات التي لها تقييم وضع راهن معتمد ÷ إجمالي السيناريوهات × 100", "تقييم الوضع الراهن", 100),
    ("assignment_completion", "نسبة إنجاز تكليفات الموظفين", "process", "percent", "higher",
     "عدد التكليفات المكتملة ÷ عدد التكليفات غير الملغاة × 100", "التكليفات والمهام", 90),
    ("card_duration", "متوسط مدة استكمال بطاقة السيناريو", "process", "days", "lower",
     "مجموع الأيام من إنشاء البطاقة إلى اعتماد بياناتها ÷ عدد البطاقات المعتمدة", "مسار المراجعة والاعتماد", 30),
    # 2.0.0 (batch 5): process KPIs over the request pipeline, computed by services/pipeline.kpi_values. The targets
    # are proposals the administrator edits (baseline/target/owner) like any other KPI.
    ("request_decision_days", "متوسط أيام قرار طلب التصميم", "process", "days", "lower",
     "مجموع الأيام من تاريخ الطلب (وإلا تاريخ تسجيله) إلى تاريخ آخر قرار (اعتماد أو رفض أو تأجيل) ÷ عدد طلبات التصميم التي صدر فيها قرار",
     "الطلب والدراسة (العملية 1)", 10),
    ("approval_handover_days", "متوسط أيام التنفيذ من الاعتماد إلى التسليم", "process", "days", "lower",
     "مجموع الأيام من تاريخ اعتماد طلب التصميم إلى تاريخ أول تسليم ÷ عدد الطلبات المعتمدة التي سلمت",
     "قرار الطلب وسجل التسليم (العمليتان 1 و2)", 120),
    ("phases_on_time", "نسبة مراحل الخطة المنجزة في موعدها", "process", "percent", "higher",
     "عدد المراحل التي اختبرت بنجاح وتاريخ إنجازها (الإنجاز الفعلي وإلا تاريخ الاختبار) لا يتجاوز نهايتها المخططة ÷ عدد المراحل ذات النهاية المخططة التي أنجزت أو حل موعدها × 100",
     "خطة المشروع ومراحلها (التطوير الأول وطلبات التعديل)", 80),
    ("acceptance_first_pass", "نسبة النجاح في اختبار القبول من المرة الأولى", "quality", "percent", "higher",
     "عدد السياقات (تطوير أول أو طلب تعديل) التي كانت نتيجة أول اجتماع اختبار قبول مغلق فيها معتمد أو معتمد بملاحظات ÷ عدد السياقات التي لها اجتماع اختبار قبول مغلق × 100 (لا يحتسب اجتماع صحح بسجل بديل)",
     "اجتماعات اختبار القبول", 80),
    ("change_close_minor", "متوسط أيام إغلاق طلب التعديل البسيط", "process", "days", "lower",
     "مجموع الأيام من تسجيل طلب التعديل البسيط إلى إغلاقه ÷ عدد طلبات التعديل البسيطة المغلقة", "طلبات التعديل والتحسين (العملية 3)", 30),
    ("change_close_major", "متوسط أيام إغلاق طلب التعديل الجوهري", "process", "days", "lower",
     "مجموع الأيام من تسجيل طلب التعديل الجوهري إلى إغلاقه ÷ عدد طلبات التعديل الجوهرية المغلقة", "طلبات التعديل والتحسين (العملية 3)", 90),
]
PROCESS_KPIS = ("request_decision_days", "approval_handover_days", "phases_on_time", "acceptance_first_pass",
                "change_close_minor", "change_close_major")


def sync_kpis(db: Session) -> None:
    existing = set(db.scalars(select(KpiDefinition.code)))
    for i, (code, name, typ, unit, direction, formula, source, target) in enumerate(DEFINITIONS):
        if code not in existing:
            db.add(KpiDefinition(code=code, name_ar=name, kpi_type=typ, unit=unit, direction=direction,
                                 formula=formula, data_source=source, target=Decimal(target),
                                 frequency="quarterly", sort_order=(i + 1) * 10, is_system=True))
    db.flush()


def _q(v) -> Decimal | None:
    return None if v is None else Decimal(str(v)).quantize(Decimal("0.01"), ROUND_HALF_UP)


# code -> (counted in the numerator, in the denominator or None = every scenario). 2.1.0: shared with breakdown()
SHARES = {
    "inventory_completion": (lambda r: r["data_status"] == "approved", None),
    "approved_share": (lambda r: r["data_status"] == "approved", None),
    "active_share": (lambda r: r["status_code"] in analytics.ACTIVE, lambda r: r["status_code"]),
    "course_linked": (lambda r: bool(r["courses"]), None),
    "measurable_objectives": (lambda r: r["objectives_measurable"] > 0 or r["has_measurable_objectives"] is True, None),
    "source_files": (lambda r: r["has_source_files"] is True, lambda r: r["has_source_files"] is not None),
    "technical_docs": (lambda r: r["has_technical_docs"] is True, lambda r: r["has_technical_docs"] is not None),
    "assessment_tools": (lambda r: r["has_assessment"] is True, lambda r: r["has_assessment"] is not None),
    "results_measured": (lambda r: r["results_measured"], None),
    "needs_development": (lambda r: r["recommendation"] in analytics.NEEDS_DEV_RECS or r["status_code"] == "needs_update",
                          None),
    "evaluated_share": (lambda r: r["eval_no"] is not None, None),
}


def breakdown(db: Session, cu: CurrentUser, k: KpiDefinition) -> dict:
    """2.1.0: the KPI's own page: which scenarios count in its numerator and denominator."""
    rows = analytics.dataset(db, cu)
    out = []
    if k.code in SHARES:
        pred, base = SHARES[k.code]
        for r in rows:
            out.append({"id": r["id"], "reference_no": r["reference_no"], "name_ar": r["name_ar"],
                        "in_base": bool(base(r)) if base else True, "counted": bool(pred(r))})
        kind = "share"
    elif k.code == "data_completeness":
        for r in rows:
            a, ap = r.get("answered", 0), r.get("applicable", 0)
            out.append({"id": r["id"], "reference_no": r["reference_no"], "name_ar": r["name_ar"], "in_base": ap > 0,
                        "counted": bool(ap) and a == ap, "detail": f"{a} / {ap}",
                        "pct": round(a * 100 / ap) if ap else None})
        kind = "completeness"
    elif k.code == "card_duration":
        for r in rows:
            if r["approved_at"]:
                d = max(0, (r["approved_at"].date() - r["created_at"].date()).days)
                out.append({"id": r["id"], "reference_no": r["reference_no"], "name_ar": r["name_ar"], "in_base": True,
                            "counted": True, "detail": f"{d}"})
        kind = "days"
    else:
        kind = "none"
    return {"kind": kind, "rows": sorted(out, key=lambda x: (not x["in_base"], not x["counted"], x["reference_no"] or ""))}


def compute_all(db: Session, cu: CurrentUser, rows: list[dict] | None = None, f: dict | None = None) -> dict[str, tuple]:
    """code -> (numerator, denominator, value) over the scenarios visible to the user."""
    rows = rows if rows is not None else analytics.dataset(db, cu)

    def share(pred, base=None):
        base_rows = [r for r in rows if base(r)] if base else rows
        num = sum(1 for r in base_rows if pred(r))
        d = len(base_rows)
        return num, d, (num * 100 / d if d else None)

    out = {code: share(pred, base) for code, (pred, base) in SHARES.items()}
    # Data completeness: pooled answered / applicable over all visible scenarios
    ans = sum(r.get("answered", 0) for r in rows)
    app_ = sum(r.get("applicable", 0) for r in rows)
    out["data_completeness"] = (ans, app_, ans * 100 / app_ if app_ else None)
    # Assignments on visible scenarios
    ids = {r["id"] for r in rows}
    st = [a.status for a in db.scalars(select(Assignment).where(Assignment.archived_at.is_(None),
                                                                 Assignment.status != "cancelled"))
          if str(a.scenario_id) in ids]
    done = sum(1 for x in st if x == "completed")
    out["assignment_completion"] = (done, len(st), done * 100 / len(st) if st else None)
    # card duration: from the creation of the card in the system (not the scenario's historical date) to approval
    durs = [(r["approved_at"].date() - r["created_at"].date()).days
            for r in rows if r["approved_at"]]
    durs = [max(0, d) for d in durs]
    out["card_duration"] = (sum(durs), len(durs), sum(durs) / len(durs) if durs else None)
    # 2.0.0: process KPIs (their own source; the 14 registry KPIs above are unchanged)
    from app.services import pipeline
    out.update(pipeline.kpi_values(db, cu, f))
    return out


def achievement(value, target, direction) -> Decimal | None:
    if value is None or target is None:
        return None
    value, target = Decimal(str(value)), Decimal(str(target))
    if direction == "higher":
        return _q(value * 100 / target) if target else None
    if value == 0:
        return Decimal("100.00") if target >= 0 else None
    return _q(target * 100 / value)


def kpi_out(k: KpiDefinition, cur: tuple | None, last: KpiRecord | None, names: dict) -> dict:
    num, den, val = cur if cur else (None, None, None)
    return {
        "id": str(k.id), "code": k.code, "name_ar": k.name_ar, "description": k.description,
        "kpi_type": k.kpi_type, "kpi_type_label": TYPE_AR[k.kpi_type], "formula": k.formula,
        "unit": k.unit, "unit_label": UNIT_AR[k.unit], "data_source": k.data_source,
        "frequency": k.frequency, "frequency_label": FREQ_AR[k.frequency], "direction": k.direction,
        "baseline": float(k.baseline) if k.baseline is not None else None,
        "target": float(k.target) if k.target is not None else None,
        "owner": k.owner, "notes": k.notes, "version": k.version,
        "numerator": num, "denominator": den, "value": float(_q(val)) if val is not None else None,
        "achievement_pct": float(a) if (a := achievement(val, k.target, k.direction)) is not None else None,
        "last_record": record_out(last, names) if last else None,
    }


def record_out(r: KpiRecord, names: dict) -> dict:
    return {"id": str(r.id), "period_start": r.period_start.isoformat(), "period_end": r.period_end.isoformat(),
            "numerator": float(r.numerator) if r.numerator is not None else None,
            "denominator": float(r.denominator) if r.denominator is not None else None,
            "value": float(r.value) if r.value is not None else None,
            "target": float(r.target) if r.target is not None else None,
            "achievement_pct": float(r.achievement_pct) if r.achievement_pct is not None else None,
            "notes": r.notes, "recorded_at": r.recorded_at.isoformat(), "recorded_by_name": names.get(r.recorded_by)}


def _names(db):
    return {u.id: u.full_name for u in db.scalars(select(User))}


def overview(db: Session, cu: CurrentUser) -> dict:
    defs = list(db.scalars(select(KpiDefinition).where(KpiDefinition.archived_at.is_(None))
                           .order_by(KpiDefinition.sort_order)))
    cur = compute_all(db, cu)
    names = _names(db)
    last = {}
    for r in db.scalars(select(KpiRecord).order_by(KpiRecord.period_end, KpiRecord.recorded_at)):
        last[r.kpi_id] = r
    t = analytics.today()
    return {"items": [kpi_out(k, cur.get(k.code), last.get(k.id), names) for k in defs],
            "as_of": t.isoformat(), "scope": "all" if cu.has("scenarios.view_all") else "assigned",
            "types": TYPE_AR, "units": UNIT_AR, "frequencies": FREQ_AR}


def get_kpi(db: Session, kpi_id) -> KpiDefinition:
    k = db.get(KpiDefinition, kpi_id)
    if k is None or k.archived_at is not None:
        raise NotFound("المؤشر غير موجود.")
    return k


def history(db: Session, k: KpiDefinition) -> list[dict]:
    names = _names(db)
    return [record_out(r, names) for r in db.scalars(select(KpiRecord).where(KpiRecord.kpi_id == k.id)
                                                     .order_by(KpiRecord.period_end.desc()))]


def update_definition(db: Session, k: KpiDefinition, data, cu: CurrentUser, ip: str | None) -> KpiDefinition:
    if k.version != data.version:
        raise Conflict("عدّل مستخدم آخر هذا المؤشر. حدّث الصفحة وأعد المحاولة.", code="version_conflict")
    vals = data.model_dump(exclude={"version"})
    before = {x: (str(getattr(k, x)) if getattr(k, x) is not None else None) for x in vals}
    for x, v in vals.items():
        setattr(k, x, v)
    k.updated_by = cu.id
    db.flush()
    audit.record(db, "update", user=cu.user, entity_type="kpi", entity_id=k.id, entity_label=k.name_ar, ip=ip,
                 changes=audit.diff(before, {x: (str(v) if v is not None else None) for x, v in vals.items()}))
    db.commit()
    return k


def record_period(db: Session, data, cu: CurrentUser, ip: str | None) -> int:
    """Store the current computed values of all KPIs (or one) for the given period."""
    if data.period_end < data.period_start:
        raise AppError("نهاية الفترة يجب أن تكون بعد بدايتها.", code="validation_error", status_code=422)
    if data.period_end > analytics.today():
        raise AppError("لا يمكن تسجيل قياس لفترة لم تنته بعد. اختر نهاية الفترة اليوم أو قبله.",
                       code="validation_error", status_code=422)
    if not cu.has("scenarios.view_all"):
        raise AppError("تسجيل القياس يتطلب الاطلاع على جميع السيناريوهات.", code="forbidden", status_code=403)
    cur = compute_all(db, cu)
    defs = list(db.scalars(select(KpiDefinition).where(KpiDefinition.archived_at.is_(None))))
    if data.kpi_id:
        defs = [k for k in defs if k.id == data.kpi_id]
    n = 0
    for k in defs:
        num, den, val = cur[k.code]
        r = db.scalar(select(KpiRecord).where(KpiRecord.kpi_id == k.id, KpiRecord.period_start == data.period_start,
                                              KpiRecord.period_end == data.period_end))
        if r is None:
            r = KpiRecord(kpi_id=k.id, period_start=data.period_start, period_end=data.period_end)
            db.add(r)
        r.numerator, r.denominator, r.value = _q(num), _q(den), _q(val)
        r.target, r.achievement_pct = k.target, achievement(val, k.target, k.direction)
        r.notes, r.recorded_by = data.notes, cu.id
        r.recorded_at = utcnow()
        n += 1
    db.flush()
    audit.record(db, "kpi_record", user=cu.user, entity_type="kpi", ip=ip,
                 note=f"{n} مؤشر للفترة {data.period_start}–{data.period_end}")
    db.commit()
    return n
