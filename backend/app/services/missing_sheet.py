"""2.1.0: "ورقة النواقص" – printable sheet of what each scenario is missing (owner's request 2026-12-19).

For every chosen scenario: its missing required data (from completeness.compute, grouped by section, with a blank
line to fill by hand or yes/no boxes) and its missing documents (no SRS / TNA document in the system and no
attachment of the matching type). Each scenario starts on its own page; the owner hands the sheet to a
staff member who collects the data, then types it in himself.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import ReferenceData
from app.models.scenario import Attachment, Scenario
from app.models.srs import SrsDocument
from app.models.tna import TnaDocument
from app.security.deps import CurrentUser
from app.services import access, analytics, completeness

TITLE = "ورقة النواقص"
LINE = "................................................"
BOX = "☐ نعم      ☐ لا"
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
    sheets = []
    for s in ss:
        c = completeness.compute(db, s)
        groups: dict = {}
        for m in c["missing"]:
            groups.setdefault(m["section"], []).append({"label": m["label"], "bool": _is_bool(m["field"])})
        sheets.append({"id": str(s.id), "ref": s.reference_no, "name": s.name_ar, "requesting": req.get(s.id),
                       "pct": c["overall_pct"],
                       "sections": [{"label": c["sections"][k]["label"], "fields": v} for k, v in groups.items()],
                       "docs": docs[s.id]})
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
        X._heading(doc, TITLE, 1, True)
        X._para(doc, f"تاريخ الإصدار: {'/'.join(reversed(d['as_of'].split('-')))}  ·  عدد السيناريوهات: {len(d['sheets'])}",
                rtl=True, size=10, color=X.GREY)
        DX._blocks(doc, [{"t": "kv", "rows": [["اسم الموظف المكلف بالجمع", LINE], ["تاريخ التسليم المطلوب", LINE]]}])
        for n, sh in enumerate(d["sheets"]):
            if n:
                X._page_break(doc)  # each scenario on its own page (owner's request)
            X._heading(doc, f"{sh['ref']} – {X.clean(sh['name'])}", 2, True)
            DX._blocks(doc, [{"t": "kv", "rows": [["الجهة الطالبة", sh["requesting"] or "غير محدد"],
                                                  ["اكتمال البيانات الحالي", f"{sh['pct']}%" if sh["pct"] is not None else "—"]]}])
            for sec in sh["sections"]:
                DX._blocks(doc, [{"t": "sec", "text": f"البيانات الناقصة – {sec['label']}"},
                                 {"t": "grid", "heads": ["الحقل", "الإجابة"],
                                  "rows": [[f["label"], BOX if f["bool"] else LINE] for f in sec["fields"]], "text": ""}])
            if not sh["sections"]:
                DX._blocks(doc, [{"t": "note", "text": "لا توجد بيانات ناقصة."}])
            DX._blocks(doc, [{"t": "sec", "text": "الوثائق الناقصة"},
                             {"t": "grid", "heads": ["الوثيقة", "تم التسليم"], "rows": [[x, "☐"] for x in sh["docs"]],
                              "text": "لا توجد وثائق ناقصة."},
                             {"t": "kv", "rows": [["ملاحظات", LINE], ["التوقيع والتاريخ", LINE]]}])
        out = io.BytesIO()
        doc.save(out)
        return out.getvalue()
    finally:
        X._PALETTE.reset(token)
