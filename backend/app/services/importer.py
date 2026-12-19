"""Scenario import from Excel / CSV (section 30).

Flow: download template -> upload (preview batch: every row validated, duplicates flagged, nothing
written to scenarios) -> correct rows in the preview -> confirm (only valid, non-duplicate rows are
imported in one transaction) -> result kept in import_batches and the audit log.

2.1.0: a row whose requesting / beneficiary entity is not in the reference list is no longer rejected: the
entity is added to the "entity" list on confirm. A row that matches an existing (non-archived) scenario by
reference number or name becomes an "update": on confirm only the fields that are still empty in that
scenario are filled; nothing that was already entered is overwritten.
"""
import csv
import io
import json
import re
import uuid
from datetime import date, datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, NotFound
from app.models.base import utcnow
from app.models.identity import User
from app.models.insights import ImportBatch
from app.models.organization import ReferenceData
from app.models.scenario import (Scenario, ScenarioAdministrative, ScenarioDevice, ScenarioObjective, ScenarioSkill, ScenarioTechnical,
                                 ScenarioTraining)
from app.security.deps import CurrentUser
from app.services import audit, lifecycle
from app.services.reference_catalog import CATEGORIES
from app.services.scenarios import _search_text, next_reference_no, normalize

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 2000

# key, Arabic header, kind, extra (ref category / required)
COLUMNS = [
    ("reference_no", "الرقم المرجعي", "ref_no", None),
    ("name_ar", "اسم السيناريو بالعربية *", "text", 250),
    ("name_en", "اسم السيناريو بالإنجليزية", "text", 250),
    ("description", "وصف السيناريو", "text", 10000),
    ("main_category_id", "التصنيف الرئيسي", "ref", "scenario_category"),
    ("sub_category_id", "التصنيف الفرعي", "ref", "scenario_subcategory"),
    ("training_type_id", "نوع التدريب", "ref", "training_type"),
    ("virtual_type_id", "نوع التقنية الافتراضية", "ref", "virtual_type"),
    ("simulation_type_id", "نوع المحاكاة", "ref", "simulation_type"),
    ("operational_status_id", "الحالة التشغيلية", "ref", "operational_status"),
    ("created_on", "تاريخ إنشاء السيناريو", "date", None),
    ("first_run_date", "تاريخ التشغيل الأول", "date", None),
    ("keywords", "الكلمات المفتاحية", "text", 500),
    ("requesting_entity_id", "الجهة الطالبة", "ref", "entity"),
    ("beneficiary_entity_id", "الجهة المستفيدة", "ref", "entity"),
    ("owner_name", "مالك السيناريو", "text", 150),
    ("development_type", "نوع التطوير (داخلي/خارجي/مشترك)", "devtype", None),
    ("developer_entity", "الجهة المطورة", "text", 200),
    ("estimated_cost", "التكلفة التقديرية", "money", None),
    ("actual_cost", "التكلفة الفعلية", "money", None),
    ("technology_id", "تقنية التدريب الافتراضي", "ref", "technology"),
    ("engine_id", "محرك التطوير", "ref", "dev_engine"),
    ("engine_version", "إصدار المحرك", "text", 50),
    ("supported_os", "نظام التشغيل المدعوم", "text", 200),
    ("headset_type", "نوع نظارات الواقع الافتراضي", "text", 200),
    ("has_source_files", "تتوفر ملفات مصدرية (نعم/لا)", "bool", None),
    ("source_location", "موقع حفظ الملفات المصدرية", "text", 500),
    ("has_technical_docs", "تتوفر وثائق فنية (نعم/لا)", "bool", None),
    ("has_operation_manual", "يتوفر دليل تشغيل (نعم/لا)", "bool", None),
    ("has_maintenance_manual", "يتوفر دليل صيانة (نعم/لا)", "bool", None),
    # 2.1.0: technical data from the SRS documents
    ("programming_language", "لغة البرمجة", "text", 100),
    ("required_devices", "الأجهزة المطلوبة (وصف)", "text", 500),
    ("min_specs", "الحد الأدنى للمواصفات", "text", 5000),
    ("recommended_specs", "المواصفات الموصى بها", "text", 5000),
    ("multi_user", "متعدد المستخدمين (نعم/لا)", "bool", None),
    ("needs_network", "يحتاج إلى شبكة (نعم/لا)", "bool", None),
    ("works_offline", "يعمل دون اتصال (نعم/لا)", "bool", None),
    ("supports_arabic", "يدعم العربية (نعم/لا)", "bool", None),
    ("supports_english", "يدعم الإنجليزية (نعم/لا)", "bool", None),
    ("technical_notes", "ملاحظات فنية (البرامج والأدوات)", "text", 10000),
    ("devices", "الأجهزة المستخدمة (جهاز في كل سطر)", "lines", 250),
    # 2.1.0: training data (tab "البيانات التدريبية"); lists take one item per line.
    ("training_need", "الحاجة التدريبية", "text", 10000),
    ("problem_addressed", "المشكلة التي يعالجها", "text", 10000),
    ("required_performance", "الأداء المطلوب", "text", 10000),
    ("target_group_id", "الفئة المستهدفة", "ref", "target_group"),
    ("trainees_per_session", "عدد المتدربين في الجلسة", "int", None),
    ("delivery_method", "طريقة التنفيذ", "text", 200),
    ("trainer_role", "دور المدرب", "text", 10000),
    ("trainee_role", "دور المتدرب", "text", 10000),
    ("knowledge_targeted", "المعارف المستهدفة", "text", 10000),
    ("behaviors_targeted", "السلوكيات المستهدفة", "text", 10000),
    ("objectives", "الأهداف التدريبية (هدف في كل سطر)", "lines", 2000),
    ("skills", "المهارات المستهدفة (مهارة في كل سطر)", "lines", 250),
]
BASIC = {"name_ar", "name_en", "description", "main_category_id", "sub_category_id", "training_type_id", "virtual_type_id",
         "simulation_type_id", "operational_status_id", "created_on", "first_run_date", "keywords"}
ADMIN = {"requesting_entity_id", "beneficiary_entity_id", "owner_name", "development_type", "developer_entity",
         "estimated_cost", "actual_cost"}
TECH = {"technology_id", "engine_id", "engine_version", "supported_os", "headset_type", "has_source_files",
        "source_location", "has_technical_docs", "has_operation_manual", "has_maintenance_manual",
        "programming_language", "required_devices", "min_specs", "recommended_specs", "multi_user", "needs_network",
        "works_offline", "supports_arabic", "supports_english", "technical_notes"}
TRAIN = {"training_need", "problem_addressed", "required_performance", "target_group_id", "trainees_per_session",
         "delivery_method", "trainer_role", "trainee_role", "knowledge_targeted", "behaviors_targeted"}
LISTS = {"objectives": (ScenarioObjective, "objective_text"), "skills": (ScenarioSkill, "skill_text"),
         "devices": (ScenarioDevice, "device_text")}
HEADERS = {normalize(h.replace("*", "").split("(")[0]): k for k, h, *_ in COLUMNS}
LABEL = {k: h.replace(" *", "") for k, h, *_ in COLUMNS}
DEVTYPE = {"داخلي": "internal", "خارجي": "external", "مشترك": "joint", "internal": "internal",
           "external": "external", "joint": "joint"}
TRUE = {"نعم", "yes", "true", "1", "y", "صح"}
FALSE = {"لا", "no", "false", "0", "n", "خطا"}
REF_NO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{2,29}$")
NEW_REF = "new:"          # clean value prefix for an entity that will be added on confirm
# reference categories that may be extended from an import file (a new sub-category is placed under the row's
# main category)
AUTO_ADD = {"entity", "scenario_category", "scenario_subcategory", "training_type", "simulation_type", "target_group",
            "technology", "dev_engine"}


# ------------------------------------------------------------------ template
def template(db: Session) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "السيناريوهات"
    ws.sheet_view.rightToLeft = True
    ws.append([h for _, h, *_ in COLUMNS])
    for i, _ in enumerate(COLUMNS, start=1):
        c = ws.cell(1, i)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="102B46")
        ws.column_dimensions[c.column_letter].width = 24
    ws.freeze_panes = "A2"
    lists = wb.create_sheet("القوائم المعتمدة")
    lists.sheet_view.rightToLeft = True
    col = 1
    for key, header, kind, cat in COLUMNS:
        if kind != "ref":
            continue
        lists.cell(1, col, header).font = Font(bold=True)
        names = db.scalars(select(ReferenceData.name_ar).where(
            ReferenceData.category == cat, ReferenceData.is_active.is_(True), ReferenceData.archived_at.is_(None))
            .order_by(ReferenceData.sort_order, ReferenceData.name_ar))
        for r, n in enumerate(names, start=2):
            lists.cell(r, col, n)
        lists.column_dimensions[lists.cell(1, col).column_letter].width = 28
        col += 1
    info = wb.create_sheet("التعليمات")
    info.sheet_view.rightToLeft = True
    for line in [
        "قالب استيراد السيناريوهات – نظام محور",
        "1. أدخل سيناريو واحدا في كل صف من ورقة «السيناريوهات» دون تغيير عناوين الأعمدة.",
        "2. الحقل الإلزامي الوحيد هو اسم السيناريو بالعربية.",
        "3. اترك الرقم المرجعي فارغا ليولده النظام، أو أدخل رقما سابقا للمحافظة عليه عند نقل الحصر.",
        "4. الحقول المرجعية تقبل الأسماء الواردة في ورقة «القوائم المعتمدة» فقط.",
        "5. التواريخ بصيغة YYYY-MM-DD أو DD/MM/YYYY، والحقول المنطقية بنعم أو لا، والتكاليف أرقام.",
        "6. يعرض النظام معاينة بالأخطاء والسجلات المكررة قبل الاستيراد، ولا يستورد شيئا إلا بعد تأكيدك.",
        "7. لا تدخل بيانات سرية أو شخصية حساسة في بيئة التطوير.",
    ]:
        info.append([line])
    info.column_dimensions["A"].width = 110
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ parsing
def _cell_text(v):
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def parse(content: bytes, filename: str) -> list[dict]:
    if len(content) > MAX_BYTES:
        raise AppError("حجم الملف يتجاوز 5 ميجابايت.", code="file_too_large", status_code=422)
    name = (filename or "").lower()
    if name.endswith(".xlsx"):
        if not content.startswith(b"PK"):
            raise AppError("الملف ليس ملف Excel صالحا.", code="bad_file_type", status_code=422)
        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception:  # noqa: BLE001
            raise AppError("تعذر قراءة ملف Excel.", code="bad_file", status_code=422) from None
        ws = wb.worksheets[0]
        table = [[_cell_text(c) for c in row] for row in ws.iter_rows(values_only=True)]
    elif name.endswith(".csv"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise AppError("يجب أن يكون ملف CSV بترميز UTF-8.", code="bad_encoding", status_code=422) from None
        table = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text))]
    else:
        raise AppError("الصيغ المقبولة: xlsx أو csv.", code="bad_file_type", status_code=422)
    if not table:
        raise AppError("الملف فارغ.", code="empty_file", status_code=422)
    header = [HEADERS.get(normalize(h.replace("*", "").split("(")[0])) for h in table[0]]
    if "name_ar" not in header:
        raise AppError("لم يتم العثور على عمود «اسم السيناريو بالعربية». استخدم القالب المعتمد.",
                       code="bad_template", status_code=422)
    rows = []
    for i, raw in enumerate(table[1:], start=2):
        if not any(x for x in raw):
            continue
        values = {k: "" for k, *_ in COLUMNS}
        for j, key in enumerate(header):
            if key and j < len(raw):
                values[key] = raw[j]
        rows.append({"row_no": i, "values": values})
    if not rows:
        raise AppError("لا توجد صفوف بيانات في الملف.", code="empty_file", status_code=422)
    if len(rows) > MAX_ROWS:
        raise AppError(f"الحد الأعلى {MAX_ROWS} صف في الملف الواحد.", code="too_many_rows", status_code=422)
    return rows


# ------------------------------------------------------------------ validation
class _Ctx:
    def __init__(self, db: Session):
        self.refs: dict[str, dict[str, ReferenceData]] = {}
        for r in db.scalars(select(ReferenceData).where(ReferenceData.archived_at.is_(None))):
            d = self.refs.setdefault(r.category, {})
            d[normalize(r.name_ar)] = r
            if r.name_en:
                d.setdefault(normalize(r.name_en), r)
            d.setdefault(normalize(r.code), r)
        self.existing_refs = {x.upper(): x for x in db.scalars(select(Scenario.reference_no))}
        self.existing_names = {}
        self.live = {}  # reference_no -> id, non-archived scenarios (the ones an import row may update)
        for sid, ref, nm in db.execute(select(Scenario.id, Scenario.reference_no, Scenario.name_ar)
                                       .where(Scenario.archived_at.is_(None))):
            self.existing_names.setdefault(normalize(nm), ref)
            self.live[ref.upper()] = sid


def _date(s: str):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def validate_row(ctx: _Ctx, values: dict) -> tuple[dict, list[str], list[str]]:
    clean, errors, warnings = {}, [], []
    for key, header, kind, extra in COLUMNS:
        raw = (values.get(key) or "").strip()
        label = LABEL[key]
        if not raw:
            if key == "name_ar":
                errors.append("اسم السيناريو بالعربية إلزامي.")
            clean[key] = None
            continue
        if kind == "text":
            if len(raw) > extra:
                errors.append(f"«{label}» يتجاوز {extra} حرفا.")
            elif key == "name_ar" and len(raw) < 2:
                errors.append("اسم السيناريو قصير جدا.")
            clean[key] = raw[:extra]
        elif kind == "ref_no":
            if not REF_NO.match(raw):
                errors.append("صيغة الرقم المرجعي غير صحيحة.")
            clean[key] = raw.upper()
        elif kind == "ref":
            item = ctx.refs.get(extra, {}).get(normalize(raw))
            if item is None and extra in AUTO_ADD and len(raw) <= 200:
                warnings.append(f"ستضاف «{raw}» إلى قائمة «{CATEGORIES[extra][0]}» عند تأكيد الاستيراد.")
                clean[key] = NEW_REF + raw
            elif item is None:
                errors.append(f"«{raw}» ليس خيارا معتمدا في «{label}».")
                clean[key] = None
            elif not item.is_active:
                errors.append(f"الخيار «{item.name_ar}» معطل في «{label}».")
                clean[key] = None
            else:
                clean[key] = str(item.id)
        elif kind == "date":
            d = _date(raw)
            if d is None:
                errors.append(f"تاريخ غير صحيح في «{label}».")
            elif d > date.today():
                errors.append(f"«{label}» في المستقبل.")
            clean[key] = d.isoformat() if d else None
        elif kind == "money":
            try:
                n = float(raw.replace(",", ""))
                if n < 0:
                    raise ValueError
                clean[key] = round(n, 2)
            except ValueError:
                errors.append(f"«{label}» يجب أن يكون رقما موجبا.")
                clean[key] = None
        elif kind == "bool":
            low = normalize(raw)
            if low in TRUE:
                clean[key] = True
            elif low in FALSE:
                clean[key] = False
            else:
                errors.append(f"«{label}» يقبل نعم أو لا.")
                clean[key] = None
        elif kind == "int":
            try:
                n = int(float(raw))
                if not 1 <= n <= 1000:
                    raise ValueError
                clean[key] = n
            except ValueError:
                errors.append(f"«{label}» يجب أن يكون عددا صحيحا من 1 إلى 1000.")
                clean[key] = None
        elif kind == "lines":
            items = [x.strip(" -•\t") for x in re.split(r"[\r\n]+", raw)]
            items = [x for x in items if x]
            if any(len(x) > extra for x in items):
                errors.append(f"بند في «{label}» يتجاوز {extra} حرفا.")
            clean[key] = [x[:extra] for x in items][:50] or None
        elif kind == "devtype":
            v = DEVTYPE.get(raw.strip().lower())
            if v is None:
                errors.append("نوع التطوير: داخلي أو خارجي أو مشترك.")
            clean[key] = v
    sub, main = clean.get("sub_category_id"), clean.get("main_category_id")
    if sub:
        sub_item = next((r for r in ctx.refs.get("scenario_subcategory", {}).values() if str(r.id) == sub), None)
        if sub_item and sub_item.parent_id and main and str(sub_item.parent_id) != main:
            errors.append("التصنيف الفرعي لا يتبع التصنيف الرئيسي المختار.")
    missing = [LABEL[k] for k in ("main_category_id", "operational_status_id", "requesting_entity_id", "technology_id")
               if not clean.get(k) and not (values.get(k) or "").strip()]
    if missing:
        warnings.append("حقول مهمة فارغة (يمكن استكمالها بعد الاستيراد): " + "، ".join(missing))
    return clean, errors, warnings


def _empty(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _fillable(db: Session, scenario_id, clean: dict) -> tuple[Scenario, list[str]]:
    """Fields the row has a value for and the existing scenario has not (never overwrite)."""
    s = db.get(Scenario, scenario_id)
    adm = db.scalar(select(ScenarioAdministrative).where(ScenarioAdministrative.scenario_id == scenario_id))
    tec = db.scalar(select(ScenarioTechnical).where(ScenarioTechnical.scenario_id == scenario_id))
    trn = db.scalar(select(ScenarioTraining).where(ScenarioTraining.scenario_id == scenario_id))
    keys = []
    for k, *_ in COLUMNS:
        if k in ("reference_no", "name_ar") or clean.get(k) is None:
            continue
        if k in LISTS:
            model = LISTS[k][0]
            if not db.scalar(select(func.count()).select_from(model).where(model.scenario_id == scenario_id)):
                keys.append(k)
            continue
        obj = s if k in BASIC else adm if k in ADMIN else trn if k in TRAIN else tec
        if obj is None or _empty(getattr(obj, k)):
            keys.append(k)
    return s, keys


def _add_lists(db: Session, sid, clean: dict, keys) -> None:
    for k in keys:
        if k in LISTS and clean.get(k):
            model, field = LISTS[k]
            for i, text in enumerate(clean[k]):
                db.add(model(scenario_id=sid, sort_order=i, **{field: text}))


def _evaluate(db: Session, rows: list[dict]) -> list[dict]:
    ctx = _Ctx(db)
    seen_refs, seen_names, seen_targets = {}, {}, set()
    out = []
    for r in rows:
        clean, errors, warnings = validate_row(ctx, r["values"])
        dup, target = None, None
        ref = clean.get("reference_no")
        nm = normalize(clean.get("name_ar") or "")
        if ref and ref in ctx.existing_refs:
            target = ctx.existing_refs[ref]
            dup = f"الرقم المرجعي موجود مسبقا ({target})."
        elif nm and nm in ctx.existing_names:
            target = ctx.existing_names[nm]
            dup = f"يوجد سيناريو بالاسم نفسه ({target})."
        elif ref and ref in seen_refs:
            dup = f"الرقم المرجعي مكرر في الملف (الصف {seen_refs[ref]})."
        elif nm and nm in seen_names:
            dup = f"الاسم مكرر في الملف (الصف {seen_names[nm]})."
        if ref:
            seen_refs.setdefault(ref, r["row_no"])
        if nm:
            seen_names.setdefault(nm, r["row_no"])
        update_of, fills = None, []
        live_id = ctx.live.get(target.upper()) if target else None
        if not errors and live_id is not None:
            if target in seen_targets:
                dup = f"صف آخر في الملف يحدّث السيناريو نفسه ({target})."
            else:
                _, fills = _fillable(db, live_id, clean)
                if fills:
                    update_of, dup = target, None
                    seen_targets.add(target)
                    warnings.insert(0, f"سيحدَّث السيناريو {target}: تملأ الحقول الفارغة فقط ("
                                    + "، ".join(LABEL[k] for k in fills) + ").")
                else:
                    dup = f"السيناريو موجود ({target}) ولا توجد حقول فارغة يملؤها هذا الصف."
        status = "error" if errors else ("update" if update_of else "duplicate" if dup else "valid")
        out.append({"row_no": r["row_no"], "values": r["values"], "errors": errors, "warnings": warnings,
                    "duplicate": dup, "status": status, "skip": r.get("skip", False), "update_of": update_of})
    return out


def _counts(b: ImportBatch, rows: list[dict]) -> None:
    b.total_rows = len(rows)
    # valid_rows = rows that confirm will write (new scenarios + updates of existing ones)
    b.valid_rows = sum(1 for r in rows if r["status"] in ("valid", "update") and not r["skip"])
    b.error_rows = sum(1 for r in rows if r["status"] == "error")
    b.duplicate_rows = sum(1 for r in rows if r["status"] == "duplicate")


def batch_out(db: Session, b: ImportBatch, with_rows: bool = True) -> dict:
    u = db.get(User, b.created_by) if b.created_by else None
    d = {"id": str(b.id), "file_name": b.file_name, "status": b.status, "total_rows": b.total_rows,
         "valid_rows": b.valid_rows, "error_rows": b.error_rows, "duplicate_rows": b.duplicate_rows,
         "imported_rows": b.imported_rows, "created_at": b.created_at.isoformat(), "created_by_name": u.full_name if u else None,
         "committed_at": b.committed_at.isoformat() if b.committed_at else None,
         "result": json.loads(b.result_summary) if b.result_summary else None, "version": b.version}
    if with_rows:
        d["rows"] = json.loads(b.payload or "[]")
        d["update_rows"] = sum(1 for r in d["rows"] if r.get("status") == "update" and not r.get("skip"))
        d["columns"] = [{"key": k, "label": LABEL[k], "kind": kind} for k, _, kind, _ in COLUMNS]
    return d


def preview(db: Session, content: bytes, filename: str, cu: CurrentUser, ip: str | None) -> ImportBatch:
    rows = _evaluate(db, parse(content, filename))
    b = ImportBatch(file_name=(filename or "import")[-200:], status="preview", payload=json.dumps(rows, ensure_ascii=False),
                    created_by=cu.id, updated_by=cu.id, imported_rows=0)
    _counts(b, rows)
    db.add(b)
    db.flush()
    audit.record(db, "upload", user=cu.user, entity_type="import_batch", entity_id=b.id, entity_label=b.file_name, ip=ip,
                 note=f"معاينة: {b.total_rows} صف، {b.valid_rows} صالح، {b.error_rows} بأخطاء، {b.duplicate_rows} مكرر")
    db.commit()
    return b


def get_batch(db: Session, batch_id) -> ImportBatch:
    b = db.get(ImportBatch, batch_id)
    if b is None or b.archived_at is not None:
        raise NotFound("عملية الاستيراد غير موجودة.")
    return b


def _editable(b: ImportBatch, version: int) -> None:
    if b.status != "preview":
        raise Conflict("انتهت هذه العملية ولا يمكن تعديلها.", code="batch_closed")
    if b.version != version:
        raise Conflict("عدّل مستخدم آخر هذه المعاينة. حدّثها وأعد المحاولة.", code="version_conflict")


def update_row(db: Session, b: ImportBatch, row_no: int, values: dict | None, skip: bool | None, version: int,
               cu: CurrentUser) -> ImportBatch:
    _editable(b, version)
    rows = json.loads(b.payload)
    target = next((r for r in rows if r["row_no"] == row_no), None)
    if target is None:
        raise NotFound("الصف غير موجود.")
    if values is not None:
        allowed = {k for k, *_ in COLUMNS}
        target["values"] = {k: str(values.get(k, target["values"].get(k, "")) or "")[:10000] for k in allowed}
    if skip is not None:
        target["skip"] = bool(skip)
    rows = _evaluate(db, rows)
    b.payload = json.dumps(rows, ensure_ascii=False)
    _counts(b, rows)
    b.updated_by = cu.id
    db.commit()
    return b


def commit(db: Session, b: ImportBatch, version: int, cu: CurrentUser, ip: str | None) -> ImportBatch:
    _editable(b, version)
    rows = _evaluate(db, json.loads(b.payload))  # re-check against the database as it is now
    ctx = _Ctx(db)
    created, updated, new_entities = [], [], {}

    def resolve(clean: dict) -> None:
        for k, _, kind, cat in COLUMNS:
            v = clean.get(k)
            if kind == "ref" and isinstance(v, str) and v.startswith(NEW_REF):
                name = v[len(NEW_REF):]
                key = (cat, normalize(name))
                if key not in new_entities:
                    item = ctx.refs.get(cat, {}).get(key[1])
                    if item is None:
                        parent = clean.get("main_category_id") if cat == "scenario_subcategory" else None
                        item = ReferenceData(category=cat, code=f"c-{uuid.uuid4().hex[:10]}", name_ar=name,
                                             parent_id=uuid.UUID(parent) if parent else None,
                                             sort_order=900, created_by=cu.id, updated_by=cu.id)
                        db.add(item)
                        db.flush()
                        ctx.refs.setdefault(cat, {})[key[1]] = item
                        audit.record(db, "create", user=cu.user, ip=ip, entity_type="reference_data", entity_id=item.id,
                                     entity_label=name, note=f"أضيفت تلقائيا من الاستيراد {b.file_name}")
                    new_entities[key] = item
                clean[k] = str(new_entities[key].id)

    for r in rows:
        if r["status"] != "update" or r["skip"]:
            continue
        clean, _, _ = validate_row(ctx, r["values"])
        sid = ctx.live.get(r["update_of"].upper())
        s, keys = _fillable(db, sid, clean)
        if not keys:
            continue
        resolve(clean)
        for k in ("created_on", "first_run_date"):
            if clean.get(k):
                clean[k] = date.fromisoformat(clean[k])
        adm = db.scalar(select(ScenarioAdministrative).where(ScenarioAdministrative.scenario_id == s.id))
        tec = db.scalar(select(ScenarioTechnical).where(ScenarioTechnical.scenario_id == s.id))
        if adm is None and any(k in ADMIN for k in keys):
            adm = ScenarioAdministrative(scenario_id=s.id, created_by=cu.id, updated_by=cu.id)
            db.add(adm)
        if tec is None and any(k in TECH for k in keys):
            tec = ScenarioTechnical(scenario_id=s.id, created_by=cu.id, updated_by=cu.id)
            db.add(tec)
        trn = db.scalar(select(ScenarioTraining).where(ScenarioTraining.scenario_id == s.id))
        if trn is None and any(k in TRAIN for k in keys):
            trn = ScenarioTraining(scenario_id=s.id, created_by=cu.id, updated_by=cu.id)
            db.add(trn)
        for k in keys:
            if k in LISTS:
                continue
            obj = s if k in BASIC else adm if k in ADMIN else trn if k in TRAIN else tec
            setattr(obj, k, clean[k])
            obj.updated_by = cu.id
        _add_lists(db, s.id, clean, keys)
        s.updated_by = cu.id
        s.search_text = _search_text(s)
        if s.data_status == "not_started":
            s.data_status = "in_progress"
        db.flush()
        audit.record(db, "update", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=f"{s.reference_no} – {s.name_ar}",
                     note=f"استكمال حقول فارغة من {b.file_name} (الصف {r['row_no']}): " + "، ".join(LABEL[k] for k in keys))
        r["imported_as"] = s.reference_no
        updated.append(s.reference_no)

    for r in rows:
        if r["status"] != "valid" or r["skip"]:
            continue
        clean, _, _ = validate_row(ctx, r["values"])
        resolve(clean)
        basic = {k: clean[k] for k in BASIC}
        for k in ("created_on", "first_run_date"):
            basic[k] = date.fromisoformat(basic[k]) if basic[k] else None
        ref = clean.get("reference_no") or next_reference_no(db)
        # Imported rows are existing scenarios (inventory); stage mapped from the operational status.
        s = Scenario(reference_no=ref, created_by=cu.id, updated_by=cu.id, origin="inventory",
                     lifecycle_stage=lifecycle.inventory_stage(db, basic.get("operational_status_id")), **basic)
        s.search_text = _search_text(s)
        if any(clean[k] is not None for k in ADMIN | TECH | TRAIN | set(LISTS)):
            s.data_status = "in_progress"
        db.add(s)
        db.flush()
        # 2.1.0 (team review): imported scenarios also get their first stage-history row
        lifecycle.record_history(db, s, None, s.lifecycle_stage, "create", cu.id, "استيراد من ملف")
        adm = {k: clean[k] for k in ADMIN}
        if any(v is not None for v in adm.values()):
            db.add(ScenarioAdministrative(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, **adm))
        tec = {k: clean[k] for k in TECH}
        if any(v is not None for v in tec.values()):
            db.add(ScenarioTechnical(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, **tec))
        trn = {k: clean[k] for k in TRAIN}
        if any(v is not None for v in trn.values()):
            db.add(ScenarioTraining(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, **trn))
        _add_lists(db, s.id, clean, LISTS)
        db.flush()
        audit.record(db, "create", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=f"{s.reference_no} – {s.name_ar}", note=f"استيراد من {b.file_name} (الصف {r['row_no']})")
        r["imported_as"] = s.reference_no
        created.append(s.reference_no)
    b.payload = json.dumps(rows, ensure_ascii=False)
    _counts(b, rows)
    b.imported_rows = len(created)
    b.status = "committed"
    b.committed_at = utcnow()
    b.updated_by = cu.id
    summary = {"imported": len(created), "updated": len(updated), "skipped_errors": b.error_rows,
               "skipped_duplicates": b.duplicate_rows,
               "skipped_by_user": sum(1 for r in rows if r["skip"] and r["status"] in ("valid", "update")),
               "reference_numbers": created, "updated_reference_numbers": updated,
               "new_entities": [e.name_ar for e in new_entities.values()]}
    b.result_summary = json.dumps(summary, ensure_ascii=False)
    audit.record(db, "import", user=cu.user, entity_type="import_batch", entity_id=b.id, entity_label=b.file_name, ip=ip,
                 note=f"تم استيراد {len(created)} سيناريو وتحديث {len(updated)}؛ تجاوز {b.error_rows} بأخطاء و{b.duplicate_rows} مكرر")
    db.commit()
    return b


def cancel(db: Session, b: ImportBatch, version: int, cu: CurrentUser, ip: str | None) -> ImportBatch:
    _editable(b, version)
    b.status = "cancelled"
    b.updated_by = cu.id
    audit.record(db, "update", user=cu.user, entity_type="import_batch", entity_id=b.id, entity_label=b.file_name, ip=ip,
                 note="إلغاء عملية الاستيراد دون استيراد أي سجل")
    db.commit()
    return b


def remove(db: Session, b: ImportBatch, cu: CurrentUser, ip: str | None) -> None:
    """Hide a batch from the import history (archived, never deleted). Scenarios it imported are untouched."""
    b.archived_at = utcnow()
    b.archived_by = cu.id
    if b.status == "preview":
        b.status = "cancelled"
    audit.record(db, "archive", user=cu.user, entity_type="import_batch", entity_id=b.id, entity_label=b.file_name, ip=ip,
                 note="حذف من سجل الاستيراد (السيناريوهات المستوردة لم تتأثر)")
    db.commit()


def undo(db: Session, b: ImportBatch, cu: CurrentUser, ip: str | None) -> int:
    """Delete permanently the scenarios this import CREATED, then hide the batch. Fields an import filled in
    existing scenarios ("update" rows) are not reverted."""
    from app.services import scenario_delete
    if b.status != "committed":
        raise Conflict("لا يوجد استيراد مؤكد للتراجع عنه.", code="batch_not_committed")
    refs = json.loads(b.result_summary or "{}").get("reference_numbers", [])
    ids = list(db.scalars(select(Scenario.id).where(Scenario.reference_no.in_(refs)))) if refs else []
    n = scenario_delete.delete_scenarios(db, ids, cu, ip, f"تراجع عن الاستيراد {b.file_name}") if ids else 0
    b = db.get(ImportBatch, b.id)
    remove(db, b, cu, ip)
    return n


def list_batches(db: Session, limit: int = 50) -> list[dict]:
    q = select(ImportBatch).where(ImportBatch.archived_at.is_(None)).order_by(ImportBatch.created_at.desc()).limit(limit)
    return [batch_out(db, b, with_rows=False) for b in db.scalars(q)]


def errors_csv(b: ImportBatch) -> bytes:
    """Rows with errors or duplicates, with the original values, so the file can be fixed and re-uploaded."""
    rows = json.loads(b.payload or "[]")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["رقم الصف", "الحالة", "الأخطاء", "التكرار"] + [LABEL[k] for k, *_ in COLUMNS])
    for r in rows:
        if r["status"] in ("valid", "update"):
            continue
        w.writerow([r["row_no"], "خطأ" if r["status"] == "error" else "مكرر", " | ".join(r["errors"]), r["duplicate"] or ""]
                   + [r["values"].get(k, "") for k, *_ in COLUMNS])
    return buf.getvalue().encode("utf-8-sig")


def count_scenarios(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Scenario)) or 0
