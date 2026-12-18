"""SRS export to Word (.docx) with python-docx: right-to-left Arabic document, sections, storyboard annex with the
scene images, and a draft/approved marking with the version label in the header of every page.

Security review A8: every value is written as plain text runs (python-docx escapes XML); characters that are not
allowed in XML are removed; no fields, macros or template placeholders are evaluated.
Template: when the server administrator places a Word file at <storage_dir>/templates/srs-template.docx, its
styles, header/footer and logo are used (the body is cleared and rebuilt). Otherwise a blank document is used.
The owner's template replaces the default by configuration (section list) + this file, no code change.
WEBP images cannot be embedded by python-docx: the annex shows a note with the file name instead (the print/PDF
view shows them).
"""
import io
import os
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.core.config import get_settings
from app.models.scenario import Attachment
from app.services.attachments import file_path

_BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
EMBEDDABLE = {"png", "jpg", "jpeg"}
STATUS_AR = {"draft": "مسودة – غير معتمدة", "approved": "معتمدة", "superseded": "معتمدة سابقا – استبدلت بإصدار أحدث"}
FONT = "IBM Plex Sans Arabic"


def clean(text) -> str:
    return _BAD_XML.sub("", str(text)) if text is not None else ""


def template_path() -> str:
    return os.path.join(get_settings().storage_dir, "templates", "srs-template.docx")


def _rtl_paragraph(p, align=WD_ALIGN_PARAGRAPH.RIGHT) -> None:
    ppr = p._p.get_or_add_pPr()
    if ppr.find(qn("w:bidi")) is None:
        ppr.insert(0, OxmlElement("w:bidi"))
    p.alignment = align


def _rtl_run(r) -> None:
    rpr = r._r.get_or_add_rPr()
    if rpr.find(qn("w:rtl")) is None:
        rpr.append(OxmlElement("w:rtl"))
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    fonts.set(qn("w:cs"), FONT)


def _para(container, text, *, bold=False, size=None, style=None, align=WD_ALIGN_PARAGRAPH.RIGHT):
    p = container.add_paragraph(style=style) if style else container.add_paragraph()
    _rtl_paragraph(p, align)
    lines = clean(text).split("\n")
    for i, line in enumerate(lines):
        r = p.add_run(line)
        _rtl_run(r)
        r.bold = bold
        if size:
            r.font.size = Pt(size)
        if i < len(lines) - 1:
            r.add_break()
    return p


def _heading(doc, text, level):
    try:
        p = doc.add_heading(level=level)
    except KeyError:  # template without heading styles
        p = doc.add_paragraph()
    _rtl_paragraph(p)
    r = p.add_run(clean(text))
    _rtl_run(r)
    r.bold = True
    return p


def _table_rtl(table) -> None:
    tpr = table._tbl.tblPr
    if tpr.find(qn("w:bidiVisual")) is None:
        tpr.append(OxmlElement("w:bidiVisual"))


def _base_document():
    path = template_path()
    if os.path.isfile(path):
        doc = Document(path)
        body = doc.element.body
        for child in list(body):
            if child.tag != qn("w:sectPr"):
                body.remove(child)
        return doc
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(11)
    return doc


def build_docx(db, info: dict) -> bytes:
    """info = services.srs.detail(...) output."""
    doc = _base_document()
    for sec in doc.sections:
        sp = sec._sectPr
        if sp.find(qn("w:bidi")) is None:
            sp.append(OxmlElement("w:bidi"))
    status = info["status"]
    mark = f"{STATUS_AR.get(status, status)} – الإصدار {info['version_no']}"
    sc = info["scenario"]
    for sec in doc.sections:
        hp = sec.header.add_paragraph()
        _rtl_paragraph(hp, WD_ALIGN_PARAGRAPH.CENTER)
        r = hp.add_run(clean(f"وثيقة المتطلبات (SRS) – {sc['reference_no']} – {mark}"))
        _rtl_run(r)
        r.bold = status != "approved"

    _para(doc, "وثيقة متطلبات السيناريو (SRS)", bold=True, size=18, align=WD_ALIGN_PARAGRAPH.CENTER)
    _para(doc, sc["name_ar"], bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER)
    if sc.get("name_en"):
        p = doc.add_paragraph(clean(sc["name_en"]))
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = [("الرقم المرجعي", sc["reference_no"]), ("الإصدار", str(info["version_no"])),
            ("حالة الوثيقة", STATUS_AR.get(status, status))]
    if info.get("change_summary"):
        meta.append(("ملخص التغيير", info["change_summary"]))
    if status != "draft":
        meta += [("تاريخ الاعتماد", (info.get("approved_at") or "")[:10]),
                 ("سجل الاعتماد", info.get("approved_by_name") or ""),
                 ("ممثل الجهة المعتمد", info.get("entity_approver") or ""),
                 ("اجتماع اعتماد المتطلبات", (info.get("meeting") or {}).get("meeting_date") or ""),
                 ("بصمة المحضر الموقع (SHA-256)", info.get("minutes_sha256") or ""),
                 ("بصمة محتوى الوثيقة (SHA-256)", info.get("content_sha256") or "")]
    else:
        meta.append(("تنبيه", "هذه مسودة غير معتمدة ولا يعتد بها قبل اعتمادها في اجتماع اعتماد المتطلبات."))
    t = doc.add_table(rows=0, cols=2)
    try:
        t.style = "Table Grid"
    except (KeyError, ValueError):
        pass
    _table_rtl(t)
    for k, v in meta:
        cells = t.add_row().cells
        cells[0].paragraphs[0].text = ""
        _rtl_paragraph(cells[0].paragraphs[0])
        _rtl_run(cells[0].paragraphs[0].add_run(clean(k)))
        cells[0].paragraphs[0].runs[0].bold = True
        _rtl_paragraph(cells[1].paragraphs[0])
        _rtl_run(cells[1].paragraphs[0].add_run(clean(v)))

    for i, s in enumerate(info["sections"], 1):
        _heading(doc, f"{i}. {s['title']}", 1)
        _para(doc, s["body"] if (s.get("body") or "").strip() else "لم يكتب محتوى لهذا القسم.")

    scenes = info["scenes"]
    _heading(doc, "ملحق: المخطط القصصي (Storyboard)", 1)
    if not scenes:
        _para(doc, "لا توجد مشاهد مسجلة.")
    labels = (("description", "الوصف"), ("interactions", "التفاعلات"), ("decision_points", "نقاط القرار"),
              ("feedback", "التغذية الراجعة"), ("notes", "ملاحظات"))
    for n, scn in enumerate(scenes, 1):
        _heading(doc, f"المشهد {n}: {scn['title']}", 2)
        if scn.get("image_att_id"):
            a = db.get(Attachment, scn["image_att_id"])
            if a is not None and a.extension in EMBEDDABLE:
                try:
                    with open(file_path(a), "rb") as f:
                        doc.add_picture(io.BytesIO(f.read()), width=Cm(14))
                    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                except Exception:  # noqa: BLE001 - a broken image must not break the export
                    _para(doc, f"[تعذر إدراج الصورة: {a.original_name}]")
            elif a is not None:
                _para(doc, f"[صورة المشهد بصيغة {a.extension.upper()} متاحة في النظام: {a.original_name}]")
        for key, label in labels:
            if (scn.get(key) or "").strip():
                p = _para(doc, f"{label}: ", bold=True)
                r = p.add_run(clean(scn[key]))
                _rtl_run(r)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def file_name(info: dict) -> str:
    ref = re.sub(r"[^A-Za-z0-9_-]+", "-", info["scenario"]["reference_no"])
    return f"SRS-{ref}-v{info['version_no']}-{info['status']}.docx"
