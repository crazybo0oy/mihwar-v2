"""SRS export to Word (.docx) with python-docx, in the owner's template layout (2.1.0, decision of 2026-12-18):

cover (navy band without logos, owner's decision 2026-12-18; Arabic + English title, document information table, organisation and
month), revision history and table of contents, the three chapters numbered 1.1, 1.2 ..., the storyboard annex
with the scene images, and the Arabic approval page with the signature boxes. Every page after the cover carries
the document title and the draft/approved marking with the version in its header, and the page number below.

Language (setting srs_language): "en" = English headings and left-to-right body, Arabic paragraphs and the
Arabic sections right-to-left (the owner's documents); "ar" = an all-Arabic right-to-left document.

Security review A8: every value is written as plain text runs (python-docx escapes XML); characters that are not
allowed in XML are removed; no user value becomes a field, macro or template placeholder. The only fields are
the table of contents and the page number, written by this module.
Template: when the server administrator places a Word file at <storage_dir>/templates/srs-template.docx, its
styles, header/footer and logo are used (the body is cleared and rebuilt). Otherwise a blank document is used.
WEBP images cannot be embedded by python-docx: the annex shows a note with the file name instead (the print/PDF
view shows them).
"""
import contextvars
import io
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.core.config import get_settings
from app.models.scenario import Attachment
from app.services.attachments import file_path
from app.services.srs_template import ARABIC_SECTIONS, CHAPTERS

_BAD_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_LATIN = re.compile(r"[A-Za-z]")
EMBEDDABLE = {"png", "jpg", "jpeg"}
STATUS_AR = {"draft": "مسودة – غير معتمدة", "approved": "معتمدة", "superseded": "معتمدة سابقا – استبدلت بإصدار أحدث"}
STATUS_EN = {"draft": "Draft – not approved", "approved": "Approved", "superseded": "Superseded"}
MONTHS_AR = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر")
FONT = "IBM Plex Sans Arabic"
NAVY, GOLD, RED, SKY, GREY = "083858", "C69B24", "981B32", "D4E4F4", "5A6B7A"
_PALETTE = contextvars.ContextVar("srs_palette", default=None)  # 2.1.0: Settings > print colours


def _c(key: str) -> str:
    """Colour of the current export (print palette from the settings), default = approved colours."""
    p = _PALETTE.get() or {}
    v = (p.get(key) or "").lstrip("#")
    return v if len(v) == 6 else {"navy": NAVY, "gold": GOLD, "red": RED, "sky": SKY}[key]


def clean(text) -> str:
    return _BAD_XML.sub("", str(text)) if text is not None else ""


def template_path() -> str:
    return os.path.join(get_settings().storage_dir, "templates", "srs-template.docx")


def is_arabic(text: str) -> bool:
    """Direction by the first strong letter (as Unicode's bidi rule): Arabic first = right-to-left."""
    m = re.search(r"[A-Za-z\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]", text or "")
    return bool(m and _ARABIC.match(m.group(0)))


# ------------------------------------------------------------------ low-level helpers
def _dir(p, rtl: bool, align=None) -> None:
    ppr = p._p.get_or_add_pPr()
    bidi = ppr.find(qn("w:bidi"))
    if rtl and bidi is None:
        ppr.insert(0, OxmlElement("w:bidi"))
    elif not rtl and bidi is not None:
        ppr.remove(bidi)
    if rtl and align in (None, WD_ALIGN_PARAGRAPH.RIGHT):
        p.alignment = None  # bidi paragraph: the default (start) is the right edge in Word and LibreOffice
    else:
        p.alignment = align if align is not None else WD_ALIGN_PARAGRAPH.LEFT


def _run(p, text, *, rtl: bool, bold=False, size=None, color=None, spacing=None):
    r = p.add_run(clean(text))
    rpr = r._r.get_or_add_rPr()
    if rtl and rpr.find(qn("w:rtl")) is None:
        rpr.append(OxmlElement("w:rtl"))
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for k in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(k), FONT)
    r.bold = bold
    if bold:  # complex-script (Arabic) bold
        rpr.append(OxmlElement("w:bCs"))
    if size:
        r.font.size = Pt(size)
        szcs = OxmlElement("w:szCs")
        szcs.set(qn("w:val"), str(int(size * 2)))
        rpr.append(szcs)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    if spacing:
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:val"), str(spacing))
        rpr.append(sp)
    return r


def _para(container, text, *, rtl=None, bold=False, size=None, color=None, align=None, style=None,
          before=None, after=None, spacing=None):
    text = clean(text)
    rtl = is_arabic(text) if rtl is None else rtl
    try:
        p = container.add_paragraph(style=style) if style else container.add_paragraph()
    except KeyError:
        p = container.add_paragraph()
    _dir(p, rtl, align)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        r = _run(p, line, rtl=rtl, bold=bold, size=size, color=color, spacing=spacing)
        if i < len(lines) - 1:
            r.add_break()
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def _heading(doc, text, level, rtl: bool, color=None):
    try:
        p = doc.add_heading(level=level)
    except KeyError:  # template without heading styles
        p = doc.add_paragraph()
    _dir(p, rtl)
    _run(p, text, rtl=rtl, bold=True, size={1: 16, 2: 13, 3: 11.5}.get(level), color=color or _c("navy"))
    return p


def _shade(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def _borders(cell, **sides) -> None:
    """sides: top/bottom/start/end = (size eighths of a point, colour) or None for no border."""
    tcpr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for side in ("top", "start", "bottom", "end"):
        el = OxmlElement(f"w:{side}")
        v = sides.get(side)
        if v:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(v[0]))
            el.set(qn("w:color"), v[1])
        else:
            el.set(qn("w:val"), "nil")
        b.append(el)
    tcpr.append(b)


def _cell_width(cell, cm: float) -> None:
    cell.width = Cm(cm)


def _fixed(table, widths_cm) -> None:
    """Fixed table layout with explicit column widths (Word and LibreOffice honour the grid)."""
    table.autofit = False
    tpr = table._tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tpr.append(lay)
    tw = OxmlElement("w:tblW")
    tw.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
    tw.set(qn("w:type"), "dxa")
    old = tpr.find(qn("w:tblW"))
    if old is not None:
        tpr.remove(old)
    tpr.append(tw)
    grid = table._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
        gc.set(qn("w:w"), str(int(w * 567)))
    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)


def _table_dir(table, rtl: bool) -> None:
    tpr = table._tbl.tblPr
    if rtl and tpr.find(qn("w:bidiVisual")) is None:
        tpr.append(OxmlElement("w:bidiVisual"))


def _grid(table) -> None:
    try:
        table.style = "Table Grid"
    except (KeyError, ValueError):
        pass


def _field(p, instr: str, placeholder: str, rtl: bool) -> None:
    """Insert a Word field (only TOC / PAGE, written here, never from user input)."""
    def fld(kind):
        r = OxmlElement("w:r")
        f = OxmlElement("w:fldChar")
        f.set(qn("w:fldCharType"), kind)
        if kind == "begin":
            f.set(qn("w:dirty"), "true")
        r.append(f)
        return r
    p._p.append(fld("begin"))
    r = OxmlElement("w:r")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r.append(it)
    p._p.append(r)
    p._p.append(fld("separate"))
    _run(p, placeholder, rtl=rtl, color=GREY)
    p._p.append(fld("end"))


def _page_break(doc) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _base_document():
    path = template_path()
    if os.path.isfile(path):
        doc = Document(path)
        body = doc.element.body
        for child in list(body):
            if child.tag != qn("w:sectPr"):
                body.remove(child)
        return doc, True
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(11)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(1.8)
    return doc, False


def _month(iso: str | None) -> str:
    try:
        y, m = int(iso[:4]), int(iso[5:7])
        return f"{MONTHS_AR[m - 1]} {y}"
    except (TypeError, ValueError, IndexError):
        return ""


# ------------------------------------------------------------------ parts
def _cover(doc, info: dict, rtl_doc: bool) -> None:
    sc, tpl, card = info["scenario"], info["template"], info.get("card") or {}
    status = info["status"]
    rows = [("رقم السيناريو", sc["reference_no"]), ("الإصدار", f"{info['version_no']}.0"),
            ("حالة الوثيقة", STATUS_AR.get(status, status)),
            ("الجهة الطالبة", card.get("requesting_entity") or "—"),
            ("التقنية والجهاز", " · ".join(x for x in (card.get("technology"), card.get("headset")) if x) or "—")]
    cover_page(doc, tpl, tag="وثيقة متطلبات البرمجيات · SRS", title=tpl["doc_title"],
               subtitle="SOFTWARE REQUIREMENTS SPECIFICATION", name_en=sc.get("name_en"), rows=rows,
               alert_row="حالة الوثيقة" if status == "draft" else None,
               month=_month(info.get("approved_at") or info.get("updated_at") or info.get("created_at")))


def cover_page(doc, tpl: dict, *, tag: str, title: str, subtitle: str, name_en: str | None, rows: list,
               alert_row: str | None, month: str) -> None:
    """The approved cover (navy band with a gold edge, no logos). Shared by the SRS and the scenario dossier."""
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_dir(t, True)  # band on the right, like the owner's covers
    row = t.rows[0]
    row.height, row.height_rule = Cm(24.6), WD_ROW_HEIGHT_RULE.EXACTLY
    band, main = row.cells[0], row.cells[1]
    _fixed(t, (3.2, 13.8))
    _shade(band, _c("navy"))
    _borders(band, end=(36, _c("gold")))
    _borders(main)
    m = main.paragraphs[0]
    _dir(m, True)
    m.paragraph_format.space_before = Pt(70)
    pr = tpl.get("print") or {}
    pos = pr.get("org_position", "below")
    center = tpl["center_name"] if pr.get("show_center", True) else ""
    org_lines = [(tpl["org_name"], 13, True), (" · ".join(x for x in (center, tpl["dept_name"]) if x), 11, False)]
    if pos == "above":
        m.paragraph_format.space_before = Pt(40)
        _run(m, org_lines[0][0], rtl=True, bold=True, size=13, color=_c("navy"))
        _para(main, org_lines[1][0], rtl=True, size=11, color=_c("navy"), after=30)
        m = main.add_paragraph()
        _dir(m, True)
    _run(m, tag, rtl=True, bold=True, size=10.5, color=_c("navy"))
    _para(main, title, rtl=True, bold=True, size=24, color=_c("navy"), before=18, after=6)
    _para(main, subtitle, rtl=False, bold=True, size=10, color=_c("gold"), before=10, spacing=40)
    if name_en:
        _para(main, name_en, rtl=False, bold=True, size=17, color=_c("navy"), after=24)
    else:
        _para(main, "", after=24)
    it = main.add_table(rows=0, cols=2)
    _table_dir(it, True)
    for k, v in rows:
        v = v or "—"
        c = it.add_row().cells
        _shade(c[0], "F4F8FC")
        for cell in c:
            _borders(cell, bottom=(6, _c("sky")))
        _dir(c[0].paragraphs[0], True)
        _run(c[0].paragraphs[0], k, rtl=True, size=10.5, color=GREY)
        _dir(c[1].paragraphs[0], is_arabic(v) or v == "—")
        _run(c[1].paragraphs[0], v, rtl=is_arabic(v), bold=True, size=10.5,
             color=_c("red") if k == alert_row else _c("navy"))
    _fixed(it, (4.2, 8.4))
    _para(main, "", before=120)
    if pos == "below":
        for text, size, bold in org_lines:
            _para(main, text, rtl=True, bold=bold, size=size, color=_c("navy"))
    _para(main, month, rtl=True, bold=True, size=11, color=_c("gold"))


def _doc_info(doc, info: dict, rtl: bool) -> None:
    T = (lambda e, a: a) if rtl else (lambda e, a: e)  # noqa: E731
    _heading(doc, T("Document Information", "معلومات الوثيقة"), 1, rtl)
    meta = [(T("Scenario reference", "الرقم المرجعي"), info["scenario"]["reference_no"]),
            (T("Version", "الإصدار"), f"{info['version_no']}.0"),
            (T("Status", "حالة الوثيقة"), (STATUS_AR if rtl else STATUS_EN).get(info["status"], info["status"]))]
    if info["status"] != "draft":
        meta += [(T("Approved on", "تاريخ الاعتماد"), (info.get("approved_at") or "")[:10]),
                 (T("Recorded by", "سجل الاعتماد"), info.get("approved_by_name") or ""),
                 (T("Client representative", "ممثل الجهة المعتمد"), info.get("entity_approver") or ""),
                 (T("Signed minutes (SHA-256)", "بصمة المحضر الموقع (SHA-256)"), info.get("minutes_sha256") or ""),
                 (T("Content (SHA-256)", "بصمة محتوى الوثيقة (SHA-256)"), info.get("content_sha256") or "")]
    t = doc.add_table(rows=0, cols=2)
    _grid(t)
    _table_dir(t, rtl)
    for k, v in meta:
        c = t.add_row().cells
        _shade(c[0], "F4F8FC")
        _dir(c[0].paragraphs[0], rtl)
        _run(c[0].paragraphs[0], k, rtl=rtl, bold=True, size=10)
        vr = is_arabic(v)
        _dir(c[1].paragraphs[0], vr)
        _run(c[1].paragraphs[0], v, rtl=vr, size=10)
    if info["status"] == "draft":
        _para(doc, T("This is an unapproved draft. It is not valid before its approval.",
                     "هذه مسودة غير معتمدة ولا يعتد بها قبل اعتمادها."), rtl=rtl, bold=True, color=_c("red"), before=6)

    _heading(doc, T("Revision History", "سجل الإصدارات"), 2, rtl)
    h = doc.add_table(rows=1, cols=4)
    _grid(h)
    _table_dir(h, rtl)
    for c, txt in zip(h.rows[0].cells, (T("Version", "الإصدار"), T("Date", "التاريخ"), T("Status", "الحالة"),
                                        T("Change summary", "ملخص التغيير"))):
        _shade(c, _c("navy"))
        _dir(c.paragraphs[0], rtl)
        _run(c.paragraphs[0], txt, rtl=rtl, bold=True, size=10, color="FFFFFF")
    for v in info.get("history") or []:
        c = h.add_row().cells
        summary = v.get("change_summary") or ("—" if v["version_no"] > 1 else T("First version", "الإصدار الأول"))
        vals = (f"{v['version_no']}.0", (v.get("approved_at") or v.get("created_at") or "")[:10],
                (STATUS_AR if rtl else STATUS_EN).get(v["status"], v["status"]), summary)
        for cell, val in zip(c, vals):
            vr = is_arabic(val)
            _dir(cell.paragraphs[0], vr if val != "—" else rtl)
            _run(cell.paragraphs[0], val, rtl=vr, size=10)

    _heading(doc, T("Table of Contents", "الفهرس"), 2, rtl)
    p = doc.add_paragraph()
    _dir(p, rtl)
    _field(p, 'TOC \\o "1-2" \\h \\z \\u', T("Right-click and choose Update Field to build the table of contents.",
                                            "انقر بالزر الأيمن واختر «تحديث الحقل» لإظهار الفهرس."), rtl)


def _body_text(doc, body: str, rtl_default: bool) -> None:
    text = clean(body or "").strip()
    if not text:
        _para(doc, "—", rtl=rtl_default, color=GREY)
        return
    for block in re.split(r"\n{2,}", text):
        for line in block.split("\n"):
            line = line.rstrip()
            if not line.strip():
                continue
            rtl = is_arabic(line) if (_ARABIC.search(line) or _LATIN.search(line)) else rtl_default
            bullet = re.match(r"^\s*[-•*]\s+(.*)$", line)
            p = _para(doc, ("•  " + bullet.group(1)) if bullet else line, rtl=rtl, after=2)
            if bullet or re.match(r"^\s*\d+[.)]\s", line):
                p.paragraph_format.left_indent = None if rtl else Cm(0.6)
                p.paragraph_format.right_indent = Cm(0.6) if rtl else None
        doc.paragraphs[-1].paragraph_format.space_after = Pt(8)


def _sections(doc, info: dict, rtl: bool) -> None:
    chapters: dict[int, list] = {}
    for s in info["sections"]:
        chapters.setdefault(s.get("chapter") or 3, []).append(s)
    for ch in sorted(chapters):
        ar, en = CHAPTERS.get(ch, ("", ""))
        _heading(doc, f"{ch}. {ar if rtl else en}", 1, rtl)
        for n, s in enumerate(chapters[ch], 1):
            arabic = rtl or s["section_code"] in ARABIC_SECTIONS
            title = s["title"] if arabic or not s.get("title_en") else s["title_en"]
            _heading(doc, f"{ch}.{n}  {title}", 2, arabic)
            _body_text(doc, s.get("body"), arabic)


def _annex(doc, db, info: dict, rtl: bool) -> None:
    T = (lambda e, a: a) if rtl else (lambda e, a: e)  # noqa: E731
    scenes = info["scenes"]
    _heading(doc, T("Annex: Storyboard", "ملحق: المخطط القصصي (Storyboard)"), 1, rtl)
    if not scenes:
        _para(doc, T("No scenes recorded.", "لا توجد مشاهد مسجلة."), rtl=rtl)
    labels = (("description", "الوصف", "Description"), ("interactions", "التفاعلات", "Interactions"),
              ("decision_points", "نقاط القرار", "Decision points"), ("feedback", "التغذية الراجعة", "Feedback"),
              ("notes", "ملاحظات", "Notes"))
    for n, scn in enumerate(scenes, 1):
        srtl = rtl or is_arabic(scn["title"])
        _heading(doc, f"{'المشهد' if srtl else 'Scene'} {n}: {scn['title']}", 2, srtl)
        if scn.get("image_att_id"):
            a = db.get(Attachment, scn["image_att_id"])
            if a is not None and a.extension in EMBEDDABLE:
                try:
                    with open(file_path(a), "rb") as f:
                        doc.add_picture(io.BytesIO(f.read()), width=Cm(14))
                    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                except Exception:  # noqa: BLE001 - a broken image must not break the export
                    _para(doc, f"[تعذر إدراج الصورة: {a.original_name}]", rtl=True)
            elif a is not None:
                _para(doc, f"[صورة المشهد بصيغة {a.extension.upper()} متاحة في النظام: {a.original_name}]", rtl=True)
        for key, lab_ar, lab_en in labels:
            if (scn.get(key) or "").strip():
                vr = is_arabic(scn[key]) or srtl
                p = _para(doc, f"{lab_ar if vr else lab_en}: ", rtl=vr, bold=True)
                _run(p, scn[key], rtl=vr)


def _approval_page(doc, info: dict) -> None:
    tpl = info["template"]
    _heading(doc, "صفحة الاعتماد", 1, True)
    _para(doc, tpl["approval_text"], rtl=True, size=12.5, before=12, after=40)
    names = tpl["signatories"] or ["التوقيع"]
    t = doc.add_table(rows=3, cols=len(names))
    _table_dir(t, True)
    for i, name in enumerate(names):
        cells = [t.rows[r].cells[i] for r in range(3)]
        for c in cells:
            _borders(c)
        _dir(cells[0].paragraphs[0], True, WD_ALIGN_PARAGRAPH.CENTER)
        _run(cells[0].paragraphs[0], name, rtl=True, bold=True, size=11, color=_c("navy"))
        t.rows[1].height, t.rows[1].height_rule = Cm(2.6), WD_ROW_HEIGHT_RULE.AT_LEAST
        _borders(cells[1], bottom=(8, _c("navy")))
        _dir(cells[2].paragraphs[0], True, WD_ALIGN_PARAGRAPH.CENTER)
        _run(cells[2].paragraphs[0], "التاريخ:  ____ / ____ / ________", rtl=True, size=10, color=GREY)
    if info["status"] == "draft":
        _para(doc, "مسودة – لا توقع قبل اعتماد المحتوى النهائي.", rtl=True, bold=True, color=_c("red"), before=24,
              align=WD_ALIGN_PARAGRAPH.CENTER)


def _header_footer(doc, info: dict, rtl: bool) -> None:
    status = info["status"]
    mark = f"{STATUS_AR.get(status, status)} – الإصدار {info['version_no']}"
    for sec in doc.sections:
        sec.different_first_page_header_footer = True  # the cover has no header
        hp = sec.header.add_paragraph()
        _dir(hp, True, WD_ALIGN_PARAGRAPH.CENTER)
        _run(hp, info["template"]["doc_title"], rtl=True, size=8, color=_c("navy"))
        _run(hp, f"  |  {info['scenario']['reference_no']} – {mark}", rtl=True, bold=status != "approved", size=8,
             color=_c("red") if status == "draft" else _c("navy"))
        foot = ((info["template"].get("print") or {}).get("footer_text") or "").strip()
        if foot:
            ft = sec.footer.add_paragraph()
            _dir(ft, is_arabic(foot), WD_ALIGN_PARAGRAPH.CENTER)
            _run(ft, foot, rtl=is_arabic(foot), size=8, color=_c("navy"))
        fp = sec.footer.add_paragraph()
        _dir(fp, rtl, WD_ALIGN_PARAGRAPH.CENTER)
        _field(fp, "PAGE", "1", rtl)


def build_docx(db, info: dict) -> bytes:
    """info = services.srs.detail(...) output."""
    token = _PALETTE.set((info["template"].get("print") or {}).get("colors"))
    try:
        return _build(db, info)
    finally:
        _PALETTE.reset(token)


def _build(db, info: dict) -> bytes:
    doc, _ = _base_document()
    rtl = info["template"]["language"] == "ar"
    for sec in doc.sections:
        sp = sec._sectPr
        if rtl and sp.find(qn("w:bidi")) is None:
            sp.append(OxmlElement("w:bidi"))
    _cover(doc, info, rtl)
    _page_break(doc)
    _doc_info(doc, info, rtl)
    _page_break(doc)
    _sections(doc, info, rtl)
    _page_break(doc)
    _annex(doc, db, info, rtl)
    _page_break(doc)
    _approval_page(doc, info)
    _header_footer(doc, info, rtl)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def file_name(info: dict) -> str:
    """The owner's naming: '<reference> - <English name> - SRS v<n> [draft].docx' (ASCII only)."""
    ref = re.sub(r"[^A-Za-z0-9_-]+", "-", info["scenario"]["reference_no"]).strip("-")
    name = re.sub(r"[^A-Za-z0-9 _-]+", "", info["scenario"].get("name_en") or "").strip()
    name = re.sub(r"\s+", " ", name)[:80]
    parts = [ref] + ([name] if name else []) + [f"SRS-v{info['version_no']}-{info['status']}"]
    return " - ".join(parts) + ".docx"


WD_SECTION_NEW_PAGE = WD_SECTION.NEW_PAGE  # kept importable for templates that add sections
