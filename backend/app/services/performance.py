"""2.1.0: performance report for a period (all years, one year, or from-to), printable.

Every figure comes from the data. Registry figures (classification, entities, technology, status, results) use the
scenario's development year (end of development, else its date in the registry); request figures use the request
date; decisions, handovers and phases use their own dates. Operational status and completeness are as of today.
"""
from collections import Counter
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.insights import KpiDefinition
from app.models.organization import ReferenceData
from app.models.scenario import Attachment, Scenario, ScenarioFile
from app.security.deps import CurrentUser
from app.services import analytics, kpis, pipeline
from app.services.analytics import UNSET
from app.services.changes import STATUS as CR_STATUS

ORIGIN_AR = {"request": "طلب تصميم جديد", "inventory": "سيناريو قائم (حصر)"}
DEV_TYPE_AR = {"internal": "داخلي", "external": "خارجي", "joint": "مشترك"}
DECISION_AR = {"approved": "معتمد", "rejected": "مرفوض", "deferred": "مؤجل", "cancelled": "ملغى"}

STORAGE = {"server": "مجلد على السيرفر", "external_disk": "قرص خارجي", "git": "مستودع Git", "cloud": "تخزين سحابي",
           "vendor": "عند الشركة المطورة", "other": "أخرى"}


def _in(d, f, t) -> bool:
    return d is not None and (f is None or d >= f) and (t is None or d <= t)


def _dist(values, order=None, top=None) -> list[dict]:
    c = Counter(v if v not in (None, "") else UNSET for v in values)
    items = [{"label": str(k), "value": v} for k, v in c.items()]
    if order:
        items.sort(key=lambda x: order.index(x["label"]) if x["label"] in order else len(order))
    else:
        items.sort(key=lambda x: (x["label"] == UNSET, -x["value"]))
    return items[:top] if top else items


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def _pct(a, b):
    return round(a * 100 / b) if b else None


def build(db: Session, cu: CurrentUser, date_from: date | None, date_to: date | None) -> dict:
    yf, yt = (date_from.year if date_from else None), (date_to.year if date_to else None)
    all_rows = analytics.dataset(db, cu)
    rows = [r for r in all_rows if (yf is None or r["dev_year"] >= yf) and (yt is None or r["dev_year"] <= yt)]
    refs = {x.id: x.name_ar for x in db.scalars(select(ReferenceData))}
    ids = [r["id"] for r in rows]
    origin_of = {str(r["id"]): r["origin"] for r in pipeline.scenarios(db, cu)}
    sim = {str(i): refs.get(t) for i, t in db.execute(select(Scenario.id, Scenario.simulation_type_id))}

    # requests (all stages, requests not yet approved included)
    period = {k: v for k, v in (("date_from", date_from), ("date_to", date_to)) if v}
    preq = pipeline.scenarios(db, cu, period)
    reqs = [r for r in preq if r["origin"] == "request"]
    decided = [r for r in pipeline.scenarios(db, cu) if r["origin"] == "request" and _in(r["decided_on"], date_from, date_to)]
    all_ids = [r["id"] for r in pipeline.scenarios(db, cu)]
    hand = [h for h in pipeline.handovers(db, all_ids) if _in(h.handover_date, date_from, date_to)]
    stage_of = {r["id"]: r["stage"] for r in pipeline.scenarios(db, cu)}
    crs = pipeline.change_requests(db, all_ids)
    ph = [p for p in pipeline.phases(db, all_ids, {c.id: c for c in crs}, stage_of)
          if _in(p["planned_end"], date_from, date_to)]
    due = [p for p in ph if p["due"]]
    acc = pipeline.effective_acceptance(pipeline.meetings(db, all_ids))
    acc = {k: v for k, v in acc.items() if _in(v[0].meeting_date, date_from, date_to)}
    first_ok = sum(1 for v in acc.values() if v[0].result in pipeline.ACCEPTED)
    ccr = [c for c in crs if _in(pipeline.local_date(c.created_at), date_from, date_to)]

    # intellectual property: the scenario has an attachment of the "الملكية الفكرية" type
    ip_type = db.scalar(select(ReferenceData.id).where(ReferenceData.category == "document_type",
                                                      ReferenceData.code == "intellectual_property"))
    ip_ids = {str(i) for i in db.scalars(select(Attachment.scenario_id).where(
        Attachment.document_type_id == ip_type, Attachment.archived_at.is_(None)))} if ip_type else set()
    ip_items = sorted(({"id": r["id"], "reference_no": r["reference_no"], "name_ar": r["name_ar"], "has": r["id"] in ip_ids}
                       for r in rows), key=lambda x: (not x["has"], x["reference_no"] or ""))

    # 2.1.0 scenario files register: is the place of the source project written on the card?
    src_type = db.scalar(select(ReferenceData.id).where(ReferenceData.category == "scenario_file_type",
                                                       ReferenceData.code == "source_project"))
    src = {}
    if src_type:
        for sid, st, loc in db.execute(select(ScenarioFile.scenario_id, ScenarioFile.storage_type, ScenarioFile.location)
                                       .where(ScenarioFile.file_type_id == src_type)):
            if loc and loc.strip():
                src[str(sid)] = (STORAGE.get(st or "", ""), loc.strip())
    src_items = sorted(({"id": r["id"], "reference_no": r["reference_no"], "name_ar": r["name_ar"], "has": r["id"] in src,
                         "place": src.get(r["id"], ("", ""))[0], "location": src.get(r["id"], ("", ""))[1]}
                        for r in rows), key=lambda x: (x["has"], x["reference_no"] or ""))

    names = {r["id"]: (r["reference_no"], r["name_ar"]) for r in pipeline.scenarios(db, cu)}
    kv = kpis.compute_all(db, cu, rows, period)
    defs = list(db.scalars(select(KpiDefinition).where(KpiDefinition.archived_at.is_(None))
                           .order_by(KpiDefinition.sort_order)))

    years = sorted({r["dev_year"] for r in rows} | {r["request_date"].year for r in reqs if r["request_date"]}
                   | {h.handover_date.year for h in hand})
    sessions = sum(r["sessions_total"] or 0 for r in rows)
    trainees = sum(r["trainees_total"] or 0 for r in rows)
    hours = sum(r["hours_total"] or 0 for r in rows)
    return {
        "period": {"from": date_from.isoformat() if date_from else None, "to": date_to.isoformat() if date_to else None},
        "as_of": analytics.today().isoformat(),
        "summary": {
            "total": len(rows), "registry_total": len(all_rows),
            "requests": len(reqs), "approved": sum(1 for r in decided if r["decision"] == "approved"),
            "rejected": sum(1 for r in decided if r["decision"] == "rejected"),
            "deferred": sum(1 for r in decided if r["decision"] == "deferred"),
            "handovers": len(hand),
            "active": sum(1 for r in rows if r["status_code"] in analytics.ACTIVE),
            "decision_days": _avg([r["decision_days"] for r in decided]),
            "on_time_pct": _pct(sum(1 for p in due if p["on_time"]), len(due)),
            "approved_data": sum(1 for r in rows if r["data_status"] == "approved"),
            "sessions": sessions, "trainees": trainees, "hours": round(hours, 1),
        },
        "origin": _dist([ORIGIN_AR.get(origin_of.get(i), origin_of.get(i)) for i in ids]),
        "stages": _dist([r["stage_label"] for r in preq]),
        "training_type": _dist([r["training_type"] for r in rows]),
        "virtual_type": _dist([r["virtual_type"] for r in rows]),
        "category": _dist([r["category"] for r in rows]),
        "sub_category": _dist([r["sub_category"] for r in rows], top=15),
        "simulation": _dist([sim.get(r["id"]) for r in rows]),
        "target_group": _dist([r["target_group"] for r in rows], top=10),
        "requesting": _dist([r["requesting"] for r in rows], top=12),
        "development_type": _dist([DEV_TYPE_AR.get(r["development_type"], r["development_type"]) for r in rows]),
        "technology": _dist([r["technology"] for r in rows]),
        "engine": _dist([r["engine"] for r in rows]),
        "headset": _dist([(r["headset_type"] or "").strip() for r in rows], top=10),
        "status": _dist([r["status"] for r in rows]),
        "decisions": _dist([DECISION_AR.get(r["decision"], r["decision"]) for r in decided]),
        "dev": {
            "phases": len(ph), "phases_due": len(due), "phases_on_time": sum(1 for p in due if p["on_time"]),
            "phases_late": sum(1 for p in ph if p["overdue"]),
            "acceptance": len(acc), "acceptance_first_pass": first_ok,
            "late_items": sorted(({"name": p["name"], "planned_end": p["planned_end"].isoformat(),
                                   "days_late": p["days_late"]} for p in ph if p["overdue"]),
                                 key=lambda x: -(x["days_late"] or 0))[:10],
        },
        "trend": [{"year": y,
                   "registered": sum(1 for r in rows if r["dev_year"] == y),
                   "requests": sum(1 for r in reqs if r["request_date"] and r["request_date"].year == y),
                   "handovers": sum(1 for h in hand if h.handover_date.year == y)} for y in years],
        "changes": {"total": len(ccr), "status": _dist([CR_STATUS.get(c.status, c.status) for c in ccr]),
                    "closed": sum(1 for c in ccr if c.status in ("completed", "closed"))},
        "results": {"with_usage": sum(1 for r in rows if r["usage_records"]),
                    "pass_rate": _avg([r["pass_rate"] for r in rows]),
                    "satisfaction": _avg([r["trainee_satisfaction"] for r in rows]),
                    "evaluated": sum(1 for r in rows if r["eval_score"] is not None),
                    "eval_score": _avg([r["eval_score"] for r in rows])},
        "ip": {"with": sum(1 for x in ip_items if x["has"]), "without": sum(1 for x in ip_items if not x["has"]),
               "items": ip_items},
        "source": {"with": sum(1 for x in src_items if x["has"]), "without": sum(1 for x in src_items if not x["has"]),
                   "items": src_items},
        "completeness": _avg([r.get("completeness") for r in rows]),
        # per-scenario rows behind every figure: lets the executive page open details on click
        "details": {
            "scenarios": [{"ref": r["reference_no"], "name": r["name_ar"], "training_type": r["training_type"],
                           "virtual_type": r["virtual_type"], "technology": r["technology"], "category": r["category"],
                           "status": r["status"], "engine": r["engine"], "requesting": r["requesting"],
                           "active": r["status_code"] in analytics.ACTIVE, "ip": r["id"] in ip_ids,
                           "trainees": r["trainees_total"] or 0, "year": r["dev_year"]} for r in rows],
            "requests": [{"ref": r["reference_no"], "name": r["name_ar"], "date": r["request_date"].isoformat() if r["request_date"] else None,
                          "stage": r["stage_label"], "requesting": r["requesting"]} for r in reqs],
            "approved": [{"ref": r["reference_no"], "name": r["name_ar"], "date": r["decided_on"].isoformat() if r["decided_on"] else None,
                          "days": r["decision_days"]} for r in decided if r["decision"] == "approved"],
            "handovers": [{"ref": names.get(h.scenario_id, ("", ""))[0], "name": names.get(h.scenario_id, ("", ""))[1],
                           "date": h.handover_date.isoformat() if h.handover_date else None} for h in hand],
            "phases": [{"scenario": names.get(p["scenario_id"], ("", ""))[1], "name": p["name"], "planned_end": p["planned_end"].isoformat() if p["planned_end"] else None,
                        "on_time": p["on_time"], "days_late": p["days_late"]} for p in due],
        },
        "kpis": [kpis.kpi_out(k, kv.get(k.code), None, {}) for k in defs],
    }


# ------------------------------------------------------------------ Word export (owner's request 2026-12-19)
TITLE = "تقرير قسم التصميم في التطوير"
SUBTITLE = "DESIGN SECTION DEVELOPMENT REPORT"
PNG = b"\x89PNG\r\n\x1a\n"


def period_text(d: dict) -> str:
    f, t = d["period"]["from"], d["period"]["to"]
    if not f and not t:
        return "كل السنوات"
    if f and t and f[:4] == t[:4] and f.endswith("-01-01") and t.endswith("-12-31"):
        return f"سنة {f[:4]}"
    return f"{f or '…'} — {t or '…'}"


def _fmt(v, suffix=""):
    if v is None:
        return "غير متوفر"
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f"{v}{suffix}"


def _dist_rows(items):
    total = sum(i["value"] for i in items) or 1
    return [[i["label"], str(i["value"]), f"{round(i['value'] * 100 / total)}%"] for i in items]


def word(db: Session, d: dict, charts: dict[str, bytes]) -> bytes:
    """The report as a Word document; `charts` are the PNG images of the page's charts, by chart key."""
    import io

    from docx.shared import Cm

    from app.services import dossier_export as DX
    from app.services import srs_export as X
    from app.services.customization import print_config
    from app.services.srs_template import doc_settings

    cfg, pc = doc_settings(db), print_config(db)
    tpl = {"org_name": cfg["srs_org_name"], "center_name": cfg["srs_center_name"], "dept_name": cfg["srs_dept_name"],
           "print": {k: pc[k] for k in ("colors", "org_position", "show_center", "footer_text")}}
    s, dv, r = d["summary"], d["dev"], d["results"]
    H = ["البند", "العدد", "النسبة من الإجمالي"]

    def dist(title, key, items):
        out = [{"t": "sec", "text": title}]
        if key in charts:
            out.append({"t": "img", "key": key})
        out.append({"t": "grid", "heads": H, "rows": _dist_rows(items), "text": "لا توجد بيانات في هذه الفترة."})
        return out

    note = {"t": "note", "text": "العدد = سيناريوهات البند، والنسبة = حصته من الإجمالي، وليست نسبة إنجاز."}
    parts = [
        ("الملخص التنفيذي", [{"t": "kv", "rows": [
            ["إجمالي السيناريوهات في الفترة", _fmt(s["total"])], ["السيناريوهات الفعالة", _fmt(s["active"])],
            ["طلبات التصميم الواردة", _fmt(s["requests"])], ["الطلبات المعتمدة", _fmt(s["approved"])],
            ["التسليمات", _fmt(s["handovers"])], ["متوسط أيام القرار", _fmt(s["decision_days"])],
            ["المراحل المنجزة في موعدها", _fmt(s["on_time_pct"], "%")], ["البطاقات المعتمدة البيانات", _fmt(s["approved_data"])],
            ["إجمالي السجل كاملًا", _fmt(s["registry_total"])]]}]),
        ("إجمالي السيناريوهات", [note, *dist("حسب نوع السجل", "origin", d["origin"]),
                                 *dist("حسب المرحلة الحالية", "stages", d["stages"])]),
        ("التصنيف", [note, *dist("نوع التدريب", "training_type", d["training_type"]),
                     *dist("نوع التقنية الافتراضية", "virtual_type", d["virtual_type"]),
                     *dist("التصنيف الرئيسي", "category", d["category"]),
                     *dist("التصنيف الفرعي", "sub_category", d["sub_category"]),
                     *dist("نوع المحاكاة", "simulation", d["simulation"]),
                     *dist("الفئة المستهدفة", "target_group", d["target_group"])]),
        ("الجهات", [note, *dist("الجهة الطالبة", "requesting", d["requesting"]),
                    *dist("نوع التطوير", "development_type", d["development_type"])]),
        ("التقنيات المستخدمة", [note, *dist("التقنية", "technology", d["technology"]),
                                *dist("محرك التطوير", "engine", d["engine"]),
                                *dist("النظارة / الجهاز", "headset", d["headset"])]),
        ("أداء القسم في التطوير", [{"t": "kv", "rows": [
            ["الطلبات الواردة", _fmt(s["requests"])], ["معتمد", _fmt(s["approved"])], ["مرفوض", _fmt(s["rejected"])],
            ["مؤجل", _fmt(s["deferred"])], ["مراحل التطوير المستحقة", _fmt(dv["phases_due"])],
            ["منجزة في موعدها", _fmt(dv["phases_on_time"])], ["متأخرة حاليًا", _fmt(dv["phases_late"])],
            ["اختبارات القبول", _fmt(dv["acceptance"])],
            ["قبول من أول مرة", f"{round(dv['acceptance_first_pass'] * 100 / dv['acceptance'])}%" if dv["acceptance"] else "غير متوفر"]]},
            *dist("قرارات الطلبات", "decisions", d["decisions"]),
            {"t": "sec", "text": "أكثر المراحل تأخرًا"},
            {"t": "grid", "heads": ["المرحلة", "التسليم المخطط", "أيام التأخير"],
             "rows": [[x["name"], x["planned_end"], str(x["days_late"])] for x in dv["late_items"]],
             "text": "لا توجد مراحل متأخرة في هذه الفترة."}]),
        ("الاتجاه السنوي", [*([{"t": "img", "key": "trend"}] if "trend" in charts else []),
                            {"t": "grid", "heads": ["السنة", "سيناريوهات مسجلة", "طلبات واردة", "تسليمات"],
                             "rows": [[str(x["year"]), str(x["registered"]), str(x["requests"]), str(x["handovers"])] for x in d["trend"]],
                             "text": "لا توجد بيانات في هذه الفترة."}]),
        ("الحالة التشغيلية (اليوم)", dist("الحالة التشغيلية", "status", d["status"])),
        ("طلبات التعديل والتحسين", [{"t": "kv", "rows": [["طلبات في الفترة", _fmt(d["changes"]["total"])],
                                                          ["منجزة أو مغلقة", _fmt(d["changes"]["closed"])]]},
                                    *dist("حسب الحالة", "changes", d["changes"]["status"])]),
        ("الاستخدام والنتائج", [{"t": "kv", "rows": [
            ["الجلسات", _fmt(s["sessions"])], ["المتدربون", _fmt(s["trainees"])], ["ساعات التدريب", _fmt(s["hours"])],
            ["سيناريوهات لها سجل استخدام", _fmt(r["with_usage"])], ["متوسط نسبة الاجتياز", _fmt(r["pass_rate"], "%")],
            ["متوسط رضا المتدربين", _fmt(r["satisfaction"])]]}]),
        ("التقييم", [{"t": "kv", "rows": [["سيناريوهات مقيّمة", _fmt(r["evaluated"])], ["متوسط درجة التقييم", _fmt(r["eval_score"])]]}]),
        ("الملكية الفكرية", [*([{"t": "img", "key": "ip"}] if "ip" in charts else []),
                             {"t": "kv", "rows": [["لها ملكية فكرية", _fmt(d["ip"]["with"])], ["بدون ملكية فكرية", _fmt(d["ip"]["without"])]]},
                             {"t": "grid", "heads": ["الرقم المرجعي", "اسم السيناريو", "الملكية الفكرية"],
                              "rows": [[x["reference_no"] or "—", x["name_ar"], "✓ مرفقة" if x["has"] else "✗ غير مرفقة"] for x in d["ip"]["items"]],
                              "text": "لا توجد سيناريوهات في هذه الفترة."},
                             {"t": "note", "text": "تُحتسب الملكية الفكرية عند إرفاق مستند من نوع «الملكية الفكرية» في مرفقات السيناريو."}]),
        ("ملفات السيناريو (المشروع المصدري)", [
            {"t": "kv", "rows": [["مكان المشروع المصدري مسجل", _fmt(d["source"]["with"])],
                                 ["غير مسجل", _fmt(d["source"]["without"])]]},
            {"t": "grid", "heads": ["الرقم المرجعي", "اسم السيناريو", "مكان الحفظ"],
             "rows": [[x["reference_no"] or "—", x["name_ar"],
                       f"✓ {x['place']} {x['location']}".strip() if x["has"] else "✗ غير مسجل"] for x in d["source"]["items"]],
             "text": "لا توجد سيناريوهات في هذه الفترة."},
            {"t": "note", "text": "السيناريو الذي لا يُعرف مكان مشروعه المصدري لا يمكن تطويره لاحقًا. يُسجَّل المكان في بطاقة "
                                  "السيناريو: البيانات الفنية > سجل ملفات السيناريو."}]),
        ("اكتمال البيانات (اليوم)", [{"t": "kv", "rows": [["متوسط اكتمال البطاقات", _fmt(d["completeness"], "%")]]}]),
        ("مؤشرات الأداء", [{"t": "grid", "heads": ["المؤشر", "البسط / المقام", "القيمة", "المستهدف"], "rows": [
            [k["name_ar"], "—" if k.get("numerator") is None else f"{_fmt(k['numerator'])} / {_fmt(k.get('denominator'))}",
             "غير متوفر" if k.get("value") is None else f"{_fmt(k['value'])}{'%' if k.get('unit') == 'percent' else ''}",
             "—" if k.get("target") is None else _fmt(k["target"])] for k in d["kpis"]], "text": "—"}]),
        ("ملاحظات على البيانات", [{"t": "box", "text": "\n".join([
            "• الجهد الفعلي بالساعات غير متوفر: النظام لا يسجّل ساعات العمل.",
            "• التكلفة الفعلية تظهر فقط إذا أُدخلت في البطاقات.",
            "• الحالة التشغيلية واكتمال البيانات كما هي اليوم، لا في الفترة المختارة.",
            "• السيناريو يُحتسب في سنة انتهاء تطويره، وإن لم توجد ففي سنة تسجيله.",
            "• القيم «غير محدد» تعني أن الحقل فارغ في البطاقة."])}]),
    ]
    period = period_text(d)
    token = X._PALETTE.set(tpl["print"].get("colors"))
    try:
        doc, _ = X._base_document()
        sp = doc.sections[0]._sectPr
        if sp.find(DX.qn("w:bidi")) is None:
            sp.append(DX.OxmlElement("w:bidi"))
        X.cover_page(doc, tpl, tag="تقرير الأداء", title=TITLE, subtitle=SUBTITLE, name_en=None,
                     rows=[("الفترة", period), ("إجمالي السيناريوهات", str(s["total"])), ("تاريخ إعداد التقرير", d["as_of"])],
                     alert_row=None, month=X._month(d["as_of"]))
        for i, (title, blocks) in enumerate(parts, 1):
            kp = X._para(doc, f"{TITLE} · {period}", rtl=True, bold=True, size=9.5, color=X._c("gold"))
            kp.paragraph_format.page_break_before = i == 1
            X._heading(doc, f"{i}. {title}", 1, True)
            for b in blocks:
                if b["t"] == "img":
                    p = doc.add_paragraph()
                    X._dir(p, True, DX.WD_ALIGN_PARAGRAPH.CENTER)
                    p.add_run().add_picture(io.BytesIO(charts[b["key"]]), width=Cm(15 if b["key"] in ("stages", "requesting", "trend") else 9.5))
                else:
                    DX._blocks(doc, [b])
        for sec in doc.sections:
            sec.different_first_page_header_footer = True
            hp = sec.header.add_paragraph()
            X._dir(hp, True, DX.WD_ALIGN_PARAGRAPH.CENTER)
            X._run(hp, f"{TITLE}  |  {period}", rtl=True, size=8, color=X._c("navy"))
            foot = (tpl["print"].get("footer_text") or "").strip()
            if foot:
                ft = sec.footer.add_paragraph()
                X._dir(ft, X.is_arabic(foot), DX.WD_ALIGN_PARAGRAPH.CENTER)
                X._run(ft, foot, rtl=X.is_arabic(foot), size=8, color=X._c("navy"))
            fp = sec.footer.add_paragraph()
            X._dir(fp, True, DX.WD_ALIGN_PARAGRAPH.CENTER)
            X._field(fp, "PAGE", "1", True)
        out = io.BytesIO()
        doc.save(out)
        return out.getvalue()
    finally:
        X._PALETTE.reset(token)
