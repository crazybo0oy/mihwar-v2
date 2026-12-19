"""2.1.0: "ورقة النواقص" – printable sheet of what each scenario is missing (owner's request 2026-12-19).

For every chosen scenario: its missing required data (from completeness.compute, grouped by section, with a blank
line to fill by hand or yes/no boxes) and its missing documents (no SRS / TNA document in the system and no
attachment of the matching type). Each scenario starts on its own page; the owner hands the sheet to a
staff member who collects the data, then types it in himself.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import ReferenceData
from app.models.scenario import Attachment, Scenario, ScenarioFile
from app.models.srs import SrsDocument
from app.models.tna import TnaDocument
from app.security.deps import CurrentUser
from app.services import access, analytics, completeness

TITLE = "ورقة النواقص"
LINE = "................................................"
BOX = "☐ نعم / Yes      ☐ لا / No"
BOOLS = {"supports_arabic", "has_run_schedule", "has_assessment", "has_pre_test", "has_post_test"}

# document checklist: (label, attachment type codes that satisfy it, system document model or None)
DOCS = [
    ("وثيقة المتطلبات (SRS)", ("srs",), SrsDocument),
    ("وثيقة تحليل الاحتياج التدريبي", ("tna",), TnaDocument),
    ("وثيقة التصميم التعليمي", ("id_doc",), None),
    ("المخطط القصصي (Storyboard)", ("storyboard",), None),
    ("الوثائق الفنية", ("technical_doc",), None),
    ("أدلة التشغيل", ("operation_manual",), None),
    ("وثيقة الملكية الفكرية", ("intellectual_property",), None),
    ("الصور", ("image",), None),
]

# English labels: the sheet is bilingual (Arabic with English below) for non-Arabic-speaking staff.
EN = {
    # sections
    "البيانات الأساسية": "Basic data", "البيانات الإدارية": "Administrative data", "البيانات التدريبية": "Training data",
    "التصميم والمحتوى": "Design and content", "البيانات الفنية": "Technical data", "الاستخدام والتشغيل": "Usage and operation",
    "النتائج والأثر": "Results and impact", "المرفقات": "Attachments", "مراجعة جودة البيانات": "Data quality review",
    # basic
    "اسم السيناريو بالعربية": "Scenario name (Arabic)", "اسم السيناريو بالإنجليزية": "Scenario name (English)",
    "وصف السيناريو": "Scenario description", "التصنيف الرئيسي": "Main category", "نوع التدريب": "Training type",
    "نوع المحاكاة": "Simulation type", "الحالة التشغيلية": "Operational status", "تاريخ الإنشاء": "Creation date",
    "تاريخ بدء التطوير": "Development start date", "تاريخ الانتهاء من التطوير": "Development end date",
    "تاريخ أول تشغيل": "First run date", "الكلمات المفتاحية": "Keywords", "الصورة التعريفية": "Cover image",
    # administrative
    "الجهة الطالبة": "Requesting entity", "القطاع": "Sector", "الإدارة": "Department", "القسم": "Section",
    "مالك السيناريو": "Scenario owner", "المسؤول عن السيناريو": "Person responsible", "الجهة المطورة": "Developer",
    "نوع التطوير": "Development type", "التكلفة التقديرية": "Estimated cost", "حالة الملكية الفكرية": "Intellectual property status",
    # training
    "الحاجة التدريبية": "Training need", "المشكلة التي يعالجها": "Problem addressed", "الأداء المطلوب": "Required performance",
    "الفئة المستهدفة": "Target group", "الأهداف التدريبية": "Training objectives", "المهارات المستهدفة": "Target skills",
    "الدورات المرتبطة": "Related courses", "مدة التدريب": "Training duration (hours)",
    "عدد المتدربين في الجلسة": "Trainees per session", "طريقة التنفيذ": "Delivery method", "دليل المدرب": "Trainer guide",
    "دليل المتدرب": "Trainee guide", "المرجع المعتمد": "Approved reference", "إجراء العمل القياسي": "Standard operating procedure",
    # design
    "وثيقة التصميم التعليمي": "Instructional design document", "وثيقة تحليل الاحتياج": "Needs analysis document",
    "قابلية قياس الأهداف": "Measurable objectives", "اللوحة القصصية": "Storyboard", "عدد المشاهد": "Number of scenes",
    "مستوى التفاعل": "Interactivity level", "التغذية الراجعة": "Feedback", "نظام النقاط": "Scoring system",
    "معايير النجاح": "Success criteria",
    # technical
    "التقنية": "Technology", "محرك التطوير": "Development engine", "إصدار السيناريو": "Scenario version",
    "أنظمة التشغيل المدعومة": "Supported operating systems", "الأجهزة المستخدمة": "Devices used",
    "عدد الأجهزة المتاحة": "Available devices", "العمل دون اتصال": "Works offline", "دعم العربية": "Arabic support",
    "توفر الملفات المصدرية": "Source files available", "مكان حفظ الملفات المصدرية": "Source files location",
    "التوثيق الفني": "Technical documentation", "دليل التشغيل": "Operation manual", "حالة الترخيص": "License status",
    "حالة الدعم الفني": "Technical support status", "حالة النسخ الاحتياطي": "Backup status",
    # usage
    "سجلات الاستخدام": "Usage records", "أماكن التشغيل": "Run locations", "جدول التشغيل": "Run schedule",
    # results
    "وجود تقييم للمتدربين": "Trainee assessment exists", "نوع أداة التقييم": "Assessment tool type",
    "الاختبار القبلي": "Pre-test", "الاختبار البعدي": "Post-test", "نسبة النجاح": "Pass rate",
    "رضا المتدربين": "Trainee satisfaction", "مصدر البيانات": "Data source", "تاريخ القياس": "Measurement date",
    "سجلات المخرجات والنتائج والأثر": "Outputs, results and impact records",
    # documents
    "وثيقة المتطلبات (SRS)": "Requirements document (SRS)", "وثيقة تحليل الاحتياج التدريبي": "Training needs analysis (TNA)",
    "المخطط القصصي (Storyboard)": "Storyboard", "الوثائق الفنية": "Technical documents", "أدلة التشغيل": "Operation manuals",
    "وثيقة الملكية الفكرية": "Intellectual property document", "الصور": "Images",
}


def en(label: str) -> str:
    return EN.get(label, "")


def bi(ar: str, english: str | None = None) -> str:
    """Arabic text with its English below it (one Word cell / paragraph)."""
    e = english if english is not None else en(ar)
    return f"{ar}\n{e}" if e else ar


def _is_bool(field: str) -> bool:
    return field.startswith("has_") or field in BOOLS


def _visible(db: Session, cu: CurrentUser) -> list[Scenario]:
    rows = db.scalars(select(Scenario).where(Scenario.archived_at.is_(None), Scenario.is_demo.is_(False))
                      .order_by(Scenario.reference_no))
    return [s for s in rows if access.can_view(cu, s)]


def _docs_missing(db: Session, ids: list) -> dict:
    types = {r.id: r.code for r in db.scalars(select(ReferenceData).where(ReferenceData.category == "document_type"))}
    have: dict = {i: set() for i in ids}
    for sid, tid in db.execute(select(Attachment.scenario_id, Attachment.document_type_id)
                               .where(Attachment.scenario_id.in_(ids), Attachment.archived_at.is_(None))):
        have[sid].add(types.get(tid))
    sys_docs = {m: {sid for sid in db.scalars(select(m.scenario_id).where(m.scenario_id.in_(ids), m.archived_at.is_(None)))}
                for m in (SrsDocument, TnaDocument)}
    return {i: [lbl for lbl, codes, model in DOCS
                if not (have[i] & set(codes)) and not (model is not None and i in sys_docs[model])] for i in ids}


def _files_missing(db: Session, ids: list) -> dict:
    """2.1.0: active scenario file kinds whose place (path or link) is not written on the card."""
    kinds = list(db.scalars(select(ReferenceData).where(ReferenceData.category == "scenario_file_type",
                                                          ReferenceData.is_active.is_(True),
                                                          ReferenceData.archived_at.is_(None))
                             .order_by(ReferenceData.sort_order, ReferenceData.name_ar)))
    have: dict = {i: set() for i in ids}
    for sid, tid, loc in db.execute(select(ScenarioFile.scenario_id, ScenarioFile.file_type_id, ScenarioFile.location)
                                    .where(ScenarioFile.scenario_id.in_(ids))):
        if loc and loc.strip():
            have[sid].add(tid)
    return {i: [(k.name_ar, k.name_en or "") for k in kinds if k.id not in have[i]] for i in ids}


def candidates(db: Session, cu: CurrentUser) -> list[dict]:
    ss = _visible(db, cu)
    req = {r["id"]: r["requesting"] for r in analytics.dataset(db, cu, include_requests=True, with_completeness=False)}
    docs = _docs_missing(db, [s.id for s in ss])
    out = []
    for s in ss:
        c = completeness.compute(db, s)
        out.append({"id": str(s.id), "ref": s.reference_no, "name": s.name_ar, "requesting": req.get(s.id),
                    "pct": c["overall_pct"], "missing": len(c["missing"]), "docs_missing": len(docs[s.id])})
    return out


def build(db: Session, cu: CurrentUser, ids: list) -> dict:
    want = {str(i) for i in ids}
    ss = [s for s in _visible(db, cu) if str(s.id) in want]
    req = {r["id"]: r["requesting"] for r in analytics.dataset(db, cu, include_requests=True, with_completeness=False)}
    docs = _docs_missing(db, [s.id for s in ss])
    files = _files_missing(db, [s.id for s in ss])
    sheets = []
    for s in ss:
        c = completeness.compute(db, s)
        groups: dict = {}
        for m in c["missing"]:
            groups.setdefault(m["section"], []).append({"label": m["label"], "en": en(m["label"]), "bool": _is_bool(m["field"])})
        sheets.append({"id": str(s.id), "ref": s.reference_no, "name": s.name_ar, "requesting": req.get(s.id),
                       "pct": c["overall_pct"],
                       "sections": [{"label": c["sections"][k]["label"], "en": en(c["sections"][k]["label"]), "fields": v}
                                    for k, v in groups.items()],
                       "docs": docs[s.id], "docs_en": [en(x) for x in docs[s.id]],
                       "files": [{"label": a, "en": e} for a, e in files[s.id]]})
    return {"as_of": analytics.today().isoformat(), "sheets": sheets}


def word(db: Session, d: dict) -> bytes:
    import io

    from app.services import dossier_export as DX
    from app.services import srs_export as X
    from app.services.customization import print_config

    pc = print_config(db)
    token = X._PALETTE.set(pc.get("colors"))
    try:
        doc, _ = X._base_document()
        sp = doc.sections[0]._sectPr
        if sp.find(DX.qn("w:bidi")) is None:
            sp.append(DX.OxmlElement("w:bidi"))
        X._heading(doc, bi(TITLE, "Missing Items Sheet"), 1, True)
        X._para(doc, f"تاريخ الإصدار / Issue date: {'/'.join(reversed(d['as_of'].split('-')))}  ·  "
                     f"عدد السيناريوهات / Scenarios: {len(d['sheets'])}", rtl=True, size=10, color=X.GREY)
        DX._blocks(doc, [{"t": "kv", "rows": [[bi("اسم الموظف المكلف بالجمع", "Staff member collecting the data"), LINE],
                                              [bi("تاريخ التسليم المطلوب", "Due date"), LINE]]}])
        for n, sh in enumerate(d["sheets"]):
            if n:
                X._page_break(doc)  # each scenario on its own page (owner's request)
            X._heading(doc, f"{sh['ref']} – {X.clean(sh['name'])}", 2, True)
            DX._blocks(doc, [{"t": "kv", "rows": [[bi("الجهة الطالبة"), sh["requesting"] or "غير محدد / Not set"],
                                                  [bi("اكتمال البيانات الحالي", "Current data completeness"),
                                                   f"{sh['pct']}%" if sh["pct"] is not None else "—"]]}])
            for sec in sh["sections"]:
                DX._blocks(doc, [{"t": "sec", "text": f"البيانات الناقصة – {sec['label']}  /  Missing data – {sec['en']}"},
                                 {"t": "grid", "heads": [bi("الحقل", "Field"), bi("الإجابة", "Answer")],
                                  "rows": [[bi(f["label"], f["en"]), BOX if f["bool"] else LINE] for f in sec["fields"]],
                                  "text": ""}])
            if not sh["sections"]:
                DX._blocks(doc, [{"t": "note", "text": "لا توجد بيانات ناقصة. / No missing data."}])
            DX._blocks(doc, [{"t": "sec", "text": "الوثائق الناقصة  /  Missing documents"},
                             {"t": "grid", "heads": [bi("الوثيقة", "Document"), bi("تم التسليم", "Delivered")],
                              "rows": [[bi(x, e), "☐"] for x, e in zip(sh["docs"], sh["docs_en"])],
                              "text": "لا توجد وثائق ناقصة. / No missing documents."},
                             {"t": "sec", "text": "أماكن حفظ ملفات السيناريو (لا ترفع الملفات، اكتب المكان فقط)  /  "
                                                  "Where the scenario files are kept (write the place only)"},
                             {"t": "grid", "heads": [bi("نوع الملف", "File type"), bi("المكان والمسار أو الرابط", "Place and path or link")],
                              "rows": [[bi(f["label"], f["en"]), LINE] for f in sh.get("files", [])],
                              "text": "كل أماكن الملفات مسجلة. / All file places are recorded."},
                             {"t": "kv", "rows": [[bi("ملاحظات", "Notes"), LINE], [bi("التوقيع والتاريخ", "Signature and date"), LINE]]}])
        out = io.BytesIO()
        doc.save(out)
        return out.getvalue()
    finally:
        X._PALETTE.reset(token)
