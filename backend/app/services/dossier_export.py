"""2.1.0: the complete scenario file ("ملف السيناريو الكامل") as one Word document, in the approved look.

The owner asked (2026-12-18) for one button that prints every document of a scenario and exports it to Word,
with the approved theme and colours. The print view (frontend/pages/dossier-print.js) builds the content from
the scenario card as a list of parts made of simple blocks; the same blocks are sent here and written to Word,
so the printed file and the Word file always hold the same content:

  sec  – a section heading                      kv   – a two-column table (label, value)
  box  – a framed text                          grid – a table with a header row
  dec  – decision options, the chosen one marked sigs – signature boxes
  note – a short grey note

The requirements document (SRS) is not sent by the browser: when srs_id is given, its chapters, storyboard and
approval page are written from the database, exactly as in the SRS export.

Security: the blocks are the user's own view of a scenario they may open (access is checked by the API); every
value is written as a plain text run (python-docx escapes XML, bad XML characters are removed); sizes are
limited by the request schema. The only Word fields are the table of contents and the page number.
"""
import io
import re
from datetime import date

from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.services import srs_export as X

MONTHS_AR = X.MONTHS_AR


def _kv(doc, rows) -> None:
    t = doc.add_table(rows=0, cols=2)
    X._table_dir(t, True)
    for k, v in rows:
        v = X.clean(v if v not in (None, "") else "—")
        c = t.add_row().cells
        X._shade(c[0], "F4F8FC")
        for cell in c:
            X._borders(cell, top=(4, X._c("sky")), bottom=(4, X._c("sky")), start=(4, X._c("sky")), end=(4, X._c("sky")))
        X._dir(c[0].paragraphs[0], True)
        X._run(c[0].paragraphs[0], X.clean(k), rtl=True, bold=True, size=10, color=X._c("navy"))
        rtl = X.is_arabic(v) or v == "—"
        X._dir(c[1].paragraphs[0], rtl)
        lines = v.split("\n")
        for i, line in enumerate(lines):
            r = X._run(c[1].paragraphs[0], line, rtl=rtl, size=10)
            if i < len(lines) - 1:
                r.add_break()
    X._fixed(t, (5.0, 12.0))
    X._para(doc, "", after=4)


def _grid(doc, heads, rows, empty) -> None:
    if not rows:
        X._para(doc, empty or "—", rtl=True, size=10, color=X.GREY)
        return
    n = len(heads) or max(len(r) for r in rows)
    t = doc.add_table(rows=1, cols=n)
    X._table_dir(t, True)
    for i, h in enumerate(heads[:n]):
        cell = t.rows[0].cells[i]
        X._shade(cell, X._c("navy"))
        X._dir(cell.paragraphs[0], True)
        X._run(cell.paragraphs[0], X.clean(h), rtl=True, bold=True, size=9.5, color="FFFFFF")
    for r in rows:
        cells = t.add_row().cells
        for i in range(n):
            v = X.clean(r[i] if i < len(r) and r[i] not in (None, "") else "—")
            X._borders(cells[i], bottom=(4, X._c("sky")))
            X._dir(cells[i].paragraphs[0], X.is_arabic(v) or v == "—")
            X._run(cells[i].paragraphs[0], v, rtl=X.is_arabic(v), size=9.5)
    X._para(doc, "", after=4)


def _box(doc, text) -> None:
    t = doc.add_table(rows=1, cols=1)
    X._table_dir(t, True)
    cell = t.rows[0].cells[0]
    X._shade(cell, "FBFCFE")
    X._borders(cell, top=(6, X._c("sky")), bottom=(6, X._c("sky")), end=(6, X._c("sky")), start=(24, X._c("gold")))
    text = X.clean(text or "").strip() or "—"
    p = cell.paragraphs[0]
    first = True
    for line in text.split("\n"):
        if not first:
            p = cell.add_paragraph()
        first = False
        X._dir(p, X.is_arabic(line) if line.strip() else True)
        X._run(p, line, rtl=X.is_arabic(line), size=10.5)
    X._fixed(t, (17.0,))
    X._para(doc, "", after=4)


def _dec(doc, labels, on) -> None:
    t = doc.add_table(rows=1, cols=max(1, len(labels)))
    X._table_dir(t, True)
    for i, lab in enumerate(labels):
        cell = t.rows[0].cells[i]
        chosen = i < len(on) and on[i]
        X._borders(cell, top=(8, X._c("navy")), bottom=(8, X._c("navy")), start=(8, X._c("navy")), end=(8, X._c("navy")))
        if chosen:
            X._shade(cell, X._c("navy"))
        X._dir(cell.paragraphs[0], True, WD_ALIGN_PARAGRAPH.CENTER)
        X._run(cell.paragraphs[0], ("☑ " if chosen else "☐ ") + X.clean(lab), rtl=True, bold=True, size=10.5,
               color="FFFFFF" if chosen else X._c("navy"))
    X._para(doc, "", after=4)


def _sigs(doc, names) -> None:
    names = [X.clean(n) for n in names] or ["التوقيع"]
    t = doc.add_table(rows=3, cols=len(names))
    X._table_dir(t, True)
    t.rows[1].height, t.rows[1].height_rule = Cm(1.8), WD_ROW_HEIGHT_RULE.AT_LEAST
    for i, name in enumerate(names):
        cells = [t.rows[r].cells[i] for r in range(3)]
        for c in cells:
            X._borders(c)
        X._dir(cells[0].paragraphs[0], True, WD_ALIGN_PARAGRAPH.CENTER)
        X._run(cells[0].paragraphs[0], name, rtl=True, bold=True, size=10, color=X._c("navy"))
        X._borders(cells[1], bottom=(8, X._c("navy")))
        X._dir(cells[2].paragraphs[0], True, WD_ALIGN_PARAGRAPH.CENTER)
        X._run(cells[2].paragraphs[0], "التاريخ:  ___ / ___ / ______", rtl=True, size=9, color=X.GREY)


_AR_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
              "ديسمبر")
_STATE_COLOR = {"done": "navy", "active": "gold", "planned": "sky", "late": "red"}


def _day(iso):
    try:
        return date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return None


def gantt_months(rows) -> list[tuple[int, int]]:
    """Month columns covering every dated row, at most 24 (same rule as doc-blocks.js ganttMonths)."""
    days = [d for r in rows for d in (_day(r[1] if len(r) > 1 else None), _day(r[2] if len(r) > 2 else None)) if d]
    if not days:
        return []
    a, b = min(days), max(days)
    out, y, m = [], a.year, a.month
    while (y, m) <= (b.year, b.month) and len(out) < 24:
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _gantt(doc, rows) -> None:
    months = gantt_months(rows)
    if not months:
        return
    t = doc.add_table(rows=1, cols=len(months) + 1)
    X._table_dir(t, True)
    head = t.rows[0].cells
    X._shade(head[0], X._c("navy"))
    for i, (y, m) in enumerate(months, 1):
        X._shade(head[i], X._c("navy"))
        X._dir(head[i].paragraphs[0], True, WD_ALIGN_PARAGRAPH.CENTER)
        X._run(head[i].paragraphs[0], f"{_AR_MONTHS[m - 1]} {str(y)[2:]}", rtl=True, bold=True,
               size=7 if len(months) > 8 else 8, color="FFFFFF")
    for r in rows:
        label = X.clean(r[0] if r else "")
        a = _day(r[1] if len(r) > 1 else None) or _day(r[2] if len(r) > 2 else None)
        z = _day(r[2] if len(r) > 2 else None) or a
        color = X._c(_STATE_COLOR.get(r[3] if len(r) > 3 else "", "sky"))
        cells = t.add_row().cells
        X._borders(cells[0], bottom=(4, X._c("sky")))
        X._dir(cells[0].paragraphs[0], X.is_arabic(label) or not label)
        X._run(cells[0].paragraphs[0], label or "—", rtl=X.is_arabic(label), size=9)
        for i, (y, m) in enumerate(months, 1):
            X._borders(cells[i], bottom=(4, X._c("sky")), start=(2, "E5EAF0"))
            if a and z and (a.year, a.month) <= (y, m) <= (z.year, z.month):
                X._shade(cells[i], color)
    first = 4.5
    X._fixed(t, (first,) + tuple(round(12.5 / len(months), 2) for _ in months))
    X._para(doc, "", after=4)


def _blocks(doc, blocks) -> None:
    for b in blocks:
        kind = b.get("t")
        if kind == "sec":
            p = X._heading(doc, X.clean(b.get("text") or ""), 2, True)
            pPr = p._p.get_or_add_pPr()
            bdr = OxmlElement("w:pBdr")
            bot = OxmlElement("w:bottom")
            for k, v in (("w:val", "single"), ("w:sz", "12"), ("w:space", "2"), ("w:color", X._c("gold"))):
                bot.set(qn(k), v)
            bdr.append(bot)
            pPr.append(bdr)
        elif kind == "kv":
            _kv(doc, [(r[0] if r else "", r[1] if len(r) > 1 else "") for r in b.get("rows") or []])
        elif kind == "box":
            _box(doc, b.get("text"))
        elif kind == "grid":
            _grid(doc, b.get("heads") or [], b.get("rows") or [], b.get("text"))
        elif kind == "dec":
            _dec(doc, b.get("heads") or [], b.get("on") or [])
        elif kind == "sigs":
            X._heading(doc, "التوقيعات", 2, True)
            _sigs(doc, b.get("heads") or [])
        elif kind == "gantt":
            _gantt(doc, b.get("rows") or [])
        elif kind == "note":
            X._para(doc, b.get("text") or "", rtl=True, size=10, color=X.GREY)


def build(db, *, scenario: dict, tpl: dict, cover_rows: list, parts: list, srs_info: dict | None, month: str,
          tag: str = "ملف السيناريو الكامل", subtitle: str = "SCENARIO COMPLETE FILE", toc: bool = True,
          alert_row=None) -> bytes:
    token = X._PALETTE.set((tpl.get("print") or {}).get("colors"))
    try:
        doc, _ = X._base_document()
        sp = doc.sections[0]._sectPr
        if sp.find(qn("w:bidi")) is None:
            sp.append(OxmlElement("w:bidi"))
        X.cover_page(doc, tpl, tag=tag, title=scenario["name_ar"],
                     subtitle=subtitle, name_en=scenario.get("name_en"), rows=cover_rows,
                     alert_row=alert_row, month=month)
        if toc:
            X._page_break(doc)
            X._heading(doc, "الفهرس", 1, True)
            tp = doc.add_paragraph()
            X._dir(tp, True)
            X._field(tp, 'TOC \\o "1-1" \\h \\z \\u', "حدّث الفهرس من Word: انقر بزر الفأرة الأيمن ثم «تحديث الحقل».", True)
        for i, part in enumerate(parts, 1):
            # page_break_before on the part's first paragraph: a separate break paragraph left an empty page
            # whenever the previous part ended at the bottom of a page
            first = None
            if part.get("kicker"):
                first = X._para(doc, part["kicker"], rtl=True, bold=True, size=9.5, color=X._c("gold"))
            h = X._heading(doc, f"{i}. {X.clean(part.get('title') or '')}", 1, True)
            (first or h).paragraph_format.page_break_before = True
            _blocks(doc, part.get("blocks") or [])
        if srs_info is not None:
            rtl = srs_info["template"]["language"] == "ar"
            # Owner's decision (2026-12-18): one file, but the SRS keeps its own approved cover page.
            X._page_break(doc)
            X._cover(doc, srs_info, rtl)
            status = X.STATUS_AR.get(srs_info["status"], srs_info["status"])
            h = X._heading(doc, f"{len(parts) + 1}. وثيقة المتطلبات – الإصدار {srs_info['version_no']} ({status})", 1, True)
            h.paragraph_format.page_break_before = True
            X._sections(doc, srs_info, rtl)
            X._page_break(doc)
            X._annex(doc, db, srs_info, rtl)
            X._page_break(doc)
            X._approval_page(doc, srs_info)
        for sec in doc.sections:
            sec.different_first_page_header_footer = True
            hp = sec.header.add_paragraph()
            X._dir(hp, True, WD_ALIGN_PARAGRAPH.CENTER)
            X._run(hp, f"{tag}  |  {scenario['reference_no']} – {X.clean(scenario['name_ar'])}", rtl=True,
                   size=8, color=X._c("navy"))
            foot = ((tpl.get("print") or {}).get("footer_text") or "").strip()
            if foot:
                ft = sec.footer.add_paragraph()
                X._dir(ft, X.is_arabic(foot), WD_ALIGN_PARAGRAPH.CENTER)
                X._run(ft, foot, rtl=X.is_arabic(foot), size=8, color=X._c("navy"))
            fp = sec.footer.add_paragraph()
            X._dir(fp, True, WD_ALIGN_PARAGRAPH.CENTER)
            X._field(fp, "PAGE", "1", True)
        out = io.BytesIO()
        doc.save(out)
        return out.getvalue()
    finally:
        X._PALETTE.reset(token)


def file_name(scenario: dict, suffix: str = "Complete-File") -> str:
    ref = re.sub(r"[^A-Za-z0-9_-]+", "-", scenario["reference_no"]).strip("-")
    name = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 _-]+", "", scenario.get("name_en") or "")).strip()[:80]
    return " - ".join([ref] + ([name] if name else []) + [suffix]) + ".docx"


TNA_STATUS = {"draft": "مسودة", "approved": "معتمدة", "superseded": "مستبدلة"}


def tna_parts(info: dict) -> list[dict]:
    """The TNA as dossier parts (Word): sections, revision history, approval and signatures."""
    blocks = []
    for i, x in enumerate(info["sections"], 1):
        blocks.append({"t": "sec", "text": f"{i}. {x['title']}"})
        blocks.append({"t": "box", "text": "" if x.get("is_default") else (x.get("body") or "")})
    hist = [[str(h["version_no"]), TNA_STATUS.get(h["status"], h["status"]), (h.get("created_at") or "")[:10],
             (h.get("approved_at") or "")[:10] or "—", h.get("change_summary") or "—"] for h in info["history"]]
    appr = [{"t": "sec", "text": "سجل الإصدارات"},
            {"t": "grid", "heads": ["الإصدار", "الحالة", "تاريخ الإنشاء", "تاريخ الاعتماد", "ملخص التغيير"], "rows": hist},
            {"t": "sec", "text": "الاعتماد"},
            {"t": "kv", "rows": [["حالة الوثيقة", TNA_STATUS.get(info["status"], info["status"])],
                                 ["اعتمدها في النظام", info.get("approved_by_name") or "—"],
                                 ["تاريخ الاعتماد", (info.get("approved_at") or "")[:10] or "—"],
                                 ["ممثل الجهة الطالبة", info.get("entity_approver") or "—"]]},
            {"t": "sigs", "heads": ["ممثل الجهة الطالبة", "معدّ الدراسة", "رئيس القسم"]}]
    return [{"kicker": "TRAINING NEEDS ANALYSIS", "title": "تحليل الاحتياج التدريبي", "blocks": blocks},
            {"kicker": "", "title": "الإصدارات والاعتماد", "blocks": appr}]


_ = Pt  # keep the import used by templates that tune sizes
