"""The six process reports (release 2.0.0, batch 5), registered in services/reports.py.

They use the same engine as the 23 registry reports (screen / print-PDF / Excel / CSV, extraction time, period and
filters on every output) but read the request pipeline through services/pipeline.py instead of analytics.dataset,
because design requests that are not approved for execution are part of these reports. Filters: date_from /
date_to (request date, or the event date where stated), stage, requesting_id, request_priority_id.
"""
from collections import defaultdict

from app.services import pipeline
from app.services.pipeline import ACCEPTED, FIRST_DEV, RESULT_AR, STAGE_AR

NA = "غير متوفر"
YES, NO = "نعم", "لا"
DEPT, ENTITY = "القسم", "الجهة الطالبة"

# code -> (title, group, description)
CATALOG = [
    ("request_register", "سجل طلبات التصميم", "خط الطلبات",
     "طلبات تصميم السيناريوهات بمرحلتها والجهة الطالبة والأولوية والقرار ومدته، أو مدة الانتظار لما لم يقرر بعد."),
    ("development_progress", "تقرير تقدم التطوير", "خط الطلبات",
     "لكل سيناريو وسياق (التطوير الأول أو طلب تعديل): مراحل الخطة ونتائج اختبارها والمتأخر منها والاجتماعات ووثيقة المتطلبات والقبول والتسليم."),
    ("acceptance_handover", "تقرير اختبارات القبول والتسليم", "خط الطلبات",
     "اجتماعات اختبار القبول المغلقة ونتائجها ورقم المحاولة، والتسليم المرتبط بها أو المسجل بتجاوز."),
    ("change_register", "سجل طلبات التعديل والتحسين", "خط الطلبات",
     "كل طلبات التعديل برقمها ومصدرها ونوعها وحجمها وحالتها وقرارها ومدة إغلاقها والإصدار الناتج."),
    ("self_approvals", "تقرير الاعتمادات الذاتية", "خط الطلبات",
     "قرارات اعتمدها من سجل البند أو أعده (طلبات التصميم، وثائق المتطلبات، طلبات التعديل) مع السند المكتوب."),
    ("entity_status", "تقرير حالة الطلبات للجهة الطالبة", "خط الطلبات",
     "لكل جهة طالبة: طلباتها وطلبات التعديل ومرحلتها والمواعيد والخطوة التالية ومن ينتظر منه الإجراء. اختر الجهة ثم اطبعه PDF."),
]
CODES = tuple(c for c, *_ in CATALOG)


def _v(v):
    return NA if v in (None, "", []) else v


def _d(d):
    return d.isoformat() if d else NA


def _cols(*pairs):
    return [{"key": k, "label": lbl} for k, lbl in pairs]


def _in_period(d, f) -> bool:
    if d is None:
        return not (f.get("date_from") or f.get("date_to"))
    return not ((f.get("date_from") and d < f["date_from"]) or (f.get("date_to") and d > f["date_to"]))


def _avg(vals):
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def _rows(ctx, **drop):
    f = {k: v for k, v in ctx["filters"].items() if k not in drop}
    return pipeline.scenarios(ctx["db"], ctx["cu"], f)


# ------------------------------------------------------------------ 1. request register
def request_register(ctx):
    rows = [r for r in _rows(ctx) if r["origin"] == "request"]
    out = [{"reference_no": r["reference_no"], "name_ar": r["name_ar"], "requesting": _v(r["requesting"]),
            "request_date": _d(r["request_date"]), "desired_date": _d(r["desired_date"]), "priority": _v(r["priority"]),
            "stage": r["stage_label"], "decision": pipeline.DECISION_AR.get(r["decision"], NA),
            "decided_on": _d(r["decided_on"]), "decision_days": _v(r["decision_days"]),
            "waiting_days": _v(r["waiting_days"]), "self_approved": YES if r["self_approved"] else NO} for r in rows]
    cols = _cols(("reference_no", "الرقم المرجعي"), ("name_ar", "اسم السيناريو"), ("requesting", "الجهة الطالبة"),
                 ("request_date", "تاريخ الطلب"), ("desired_date", "التاريخ المرغوب"), ("priority", "أولوية الطلب"),
                 ("stage", "المرحلة"), ("decision", "القرار"), ("decided_on", "تاريخ القرار"),
                 ("decision_days", "أيام حتى القرار"), ("waiting_days", "أيام الانتظار دون قرار"),
                 ("self_approved", "اعتماد ذاتي"))
    summary = [("عدد الطلبات", len(rows))]
    for s in STAGE_AR:
        n = sum(1 for r in rows if r["stage"] == s)
        if n:
            summary.append((STAGE_AR[s], n))
    summary.append(("متوسط أيام القرار", _v(_avg(r["decision_days"] for r in rows))))
    return cols, out, summary


# ------------------------------------------------------------------ shared context data
def _process_data(ctx, rows):
    db = ctx["db"]
    ids = [r["id"] for r in rows]
    crs = pipeline.change_requests(db, ids)
    cr_by = {c.id: c for c in crs}
    phases = pipeline.phases(db, ids, cr_by, {r["id"]: r["stage"] for r in rows})
    mtgs = pipeline.meetings(db, ids)
    return {"crs": crs, "cr_by": cr_by, "phases": phases, "meetings": mtgs,
            "acceptance": pipeline.effective_acceptance(mtgs), "handovers": pipeline.handovers(db, ids),
            "srs": pipeline.srs_docs(db, ids)}


def _ctx_label(cr_by, cr_id):
    return (cr_by[cr_id].request_no or "طلب تعديل") if cr_id in cr_by else FIRST_DEV


# ------------------------------------------------------------------ 2. development progress
def development_progress(ctx):
    rows = _rows(ctx)
    by_id = {r["id"]: r for r in rows}
    d = _process_data(ctx, rows)
    from app.services.changes import STATUS
    keys = set()
    for r in rows:
        if r["stage"] in ("approved_for_execution", "in_development", "acceptance"):
            keys.add((r["id"], None))
    for c in d["crs"]:
        if c.status in ("approved", "in_progress"):
            keys.add((c.scenario_id, c.id))
    ph, mt, srs, ho = defaultdict(list), defaultdict(list), defaultdict(list), {}
    for p in d["phases"]:
        ph[(p["scenario_id"], p["change_req_id"])].append(p)
    for m in d["meetings"]:
        mt[(m.scenario_id, m.change_req_id)].append(m)
    for s in d["srs"]:
        srs[(s.scenario_id, s.change_req_id)].append(s)
    for h in d["handovers"]:
        ho.setdefault((h.scenario_id, h.change_req_id), h)
    keys |= set(ph) | set(mt) | set(srs)
    out = []
    for sid, cr_id in sorted(keys, key=lambda k: (by_id[k[0]]["reference_no"], k[1] is not None, str(k[1]))):
        r, cr = by_id[sid], d["cr_by"].get(cr_id)
        p = ph.get((sid, cr_id), [])
        pending = sorted((x for x in p if not x["passed"] and x["planned_end"]), key=lambda x: x["planned_end"])
        acc = d["acceptance"].get((sid, cr_id), [])
        approved_srs = [s for s in srs.get((sid, cr_id), []) if s.status in ("approved", "superseded")]
        draft = any(s.status == "draft" for s in srs.get((sid, cr_id), []))
        h = ho.get((sid, cr_id))
        out.append({
            "reference_no": r["reference_no"], "name_ar": r["name_ar"], "context": _ctx_label(d["cr_by"], cr_id),
            "status": STATUS.get(cr.status, cr.status) if cr else r["stage_label"],
            "phases": len(p), "passed": sum(1 for x in p if x["passed"]),
            "failed": sum(1 for x in p if x["test_result"] == "fail"), "overdue": sum(1 for x in p if x["overdue"]),
            "next_phase": f'{pending[0]["name"]} ({pending[0]["planned_end"].isoformat()})' if pending else NA,
            "meetings": len(mt.get((sid, cr_id), [])),
            "srs": (f"الإصدار {approved_srs[-1].version_no} معتمد" if approved_srs else
                    ("مسودة" if draft else NA)),
            "acceptance": RESULT_AR.get(acc[-1].result, acc[-1].result) if acc else NA,
            "handover": _d(h.handover_date) if h else NA,
        })
    cols = _cols(("reference_no", "الرقم المرجعي"), ("name_ar", "اسم السيناريو"), ("context", "السياق"),
                 ("status", "المرحلة / الحالة"), ("phases", "المراحل"), ("passed", "اختبرت بنجاح"),
                 ("failed", "لم تنجح"), ("overdue", "متأخرة"), ("next_phase", "المرحلة التالية (النهاية المخططة)"),
                 ("meetings", "الاجتماعات"), ("srs", "وثيقة المتطلبات"), ("acceptance", "آخر نتيجة قبول"),
                 ("handover", "تاريخ التسليم"))
    return cols, out, [("السياقات", len(out)), ("المراحل", sum(x["phases"] for x in out)),
                       ("المراحل المتأخرة", sum(x["overdue"] for x in out))]


# ------------------------------------------------------------------ 3. acceptance & handover
def acceptance_handover(ctx):
    f = ctx["filters"]
    rows = _rows(ctx, date_from=1, date_to=1)
    by_id = {r["id"]: r for r in rows}
    d = _process_data(ctx, rows)
    depts = pipeline.departments(ctx["db"])
    ho_by_mtg = {h.acceptance_mtg_id: h for h in d["handovers"] if h.acceptance_mtg_id}
    out = []
    first = []
    for (sid, cr_id), ms in d["acceptance"].items():
        first.append(ms[0].result in ACCEPTED)
        for i, m in enumerate(ms, start=1):
            if not _in_period(m.meeting_date, f):
                continue
            h = ho_by_mtg.get(m.id)
            out.append(_acc_row(by_id[sid], _ctx_label(d["cr_by"], cr_id), m, i, h, depts))
    for h in d["handovers"]:
        if not h.acceptance_mtg_id and _in_period(h.handover_date, f):
            out.append(_acc_row(by_id[h.scenario_id], _ctx_label(d["cr_by"], h.change_req_id), None, None, h, depts))
    out.sort(key=lambda x: (x["reference_no"], x["context"], x["meeting_date"] if x["meeting_date"] != NA else x["handover_date"]))
    cols = _cols(("reference_no", "الرقم المرجعي"), ("name_ar", "اسم السيناريو"), ("context", "السياق"),
                 ("meeting_date", "تاريخ اختبار القبول"), ("attempt", "المحاولة"), ("result", "النتيجة"),
                 ("entity_rep", "ممثل الجهة"), ("minutes", "محضر موقع"), ("handover_date", "تاريخ التسليم"),
                 ("receiving", "القسم المستلم"), ("receiver", "المستلم"), ("version", "الإصدار"),
                 ("override", "سبب التسليم دون قبول"))
    ok = sum(1 for x in first if x)
    return cols, out, [("اجتماعات القبول", sum(1 for x in out if x["meeting_date"] != NA)),
                       ("التسليمات", sum(1 for x in out if x["handover_date"] != NA)),
                       ("النجاح من المرة الأولى", f"{round(ok * 100 / len(first))}٪" if first else NA)]


def _acc_row(r, context, m, attempt, h, depts):
    return {"reference_no": r["reference_no"], "name_ar": r["name_ar"], "context": context,
            "meeting_date": _d(m.meeting_date) if m else NA, "attempt": attempt if attempt else NA,
            "result": RESULT_AR.get(m.result, m.result) if m else NA,
            "entity_rep": _v(m.entity_rep_name) if m else NA, "minutes": (YES if m.minutes_att_id else NO) if m else NA,
            "handover_date": _d(h.handover_date) if h else NA, "receiving": _v(depts.get(h.receiving_dept_id)) if h else NA,
            "receiver": h.receiver_name if h else NA, "version": h.version_label if h else NA,
            "override": _v(h.override_reason) if h else NA}


# ------------------------------------------------------------------ 4. change requests register
def change_register(ctx):
    from app.services.changes import SIZES, SOURCES, STATUS, TYPES
    f = ctx["filters"]
    rows = _rows(ctx, date_from=1, date_to=1, requesting_id=1, stage=1, request_priority_id=1)
    by_id = {r["id"]: r for r in rows}
    refs = pipeline._refs(ctx["db"])
    crs = [c for c in pipeline.change_requests(ctx["db"], list(by_id))
           if _in_period(pipeline.local_date(c.created_at), f)
           and (not f.get("requesting_id") or str(c.requesting_entity_id) == str(f["requesting_id"]))
           and (not f.get("request_priority_id") or str(c.priority_id) == str(f["request_priority_id"]))]
    out = []
    for c in crs:
        r = by_id[c.scenario_id]
        out.append({"request_no": _v(c.request_no), "reference_no": r["reference_no"], "name_ar": r["name_ar"],
                    "source": SOURCES.get(c.source, c.source),
                    "requesting": _v(refs[c.requesting_entity_id].name_ar if c.requesting_entity_id in refs else None),
                    "type": _v(TYPES.get(c.change_type)), "size": _v(SIZES.get(c.change_size)),
                    "status": STATUS.get(c.status, c.status),
                    "priority": _v(refs[c.priority_id].name_ar if c.priority_id in refs else None),
                    "created": _d(pipeline.local_date(c.created_at)), "decided": _d(pipeline.local_date(c.decided_at)),
                    "self_approved": YES if c.self_approved else NO, "closed": _d(pipeline.local_date(c.closed_at)),
                    "close_days": _v(pipeline.cr_close_days(c)), "version": _v(c.closed_version)})
    cols = _cols(("request_no", "رقم الطلب"), ("reference_no", "الرقم المرجعي"), ("name_ar", "السيناريو"),
                 ("source", "المصدر"), ("requesting", "الجهة الطالبة"), ("type", "نوع التعديل"), ("size", "الحجم"),
                 ("status", "الحالة"), ("priority", "الأولوية"), ("created", "تاريخ التسجيل"),
                 ("decided", "تاريخ القرار"), ("self_approved", "اعتماد ذاتي"), ("closed", "تاريخ الإغلاق"),
                 ("close_days", "أيام حتى الإغلاق"), ("version", "الإصدار الناتج"))
    summary = [("طلبات التعديل", len(out)),
               ("المفتوحة", sum(1 for c in crs if c.status in pipeline.CR_OPEN)),
               ("المغلقة", sum(1 for c in crs if c.status == "completed")),
               ("متوسط أيام إغلاق البسيط", _v(_avg(pipeline.cr_close_days(c) for c in crs if c.change_size == "minor"))),
               ("متوسط أيام إغلاق الجوهري", _v(_avg(pipeline.cr_close_days(c) for c in crs if c.change_size == "major")))]
    return cols, out, summary


# ------------------------------------------------------------------ 5. self-approvals
SOD_AR = {"off": "معطل", "warn": "تنبيه", "enforce": "منع"}


def self_approvals(ctx):
    f = ctx["filters"]
    rows = _rows(ctx, date_from=1, date_to=1)
    by_id = {r["id"]: r for r in rows}
    names = pipeline.names(ctx["db"])
    out = []
    for r in rows:
        if r["self_approved"] and _in_period(r["decided_on"], f):
            out.append({"kind": "طلب تصميم", "number": r["reference_no"], "name_ar": r["name_ar"],
                        "by": _v(names.get(r["decided_by"])), "on": _d(r["decided_on"]),
                        "reason": _v(r["self_approval_reason"]), "mode": SOD_AR.get(r["sod_mode"], NA)})
    for s in pipeline.srs_docs(ctx["db"], list(by_id)):
        on = pipeline.local_date(s.approved_at)
        if s.self_approved and _in_period(on, f):
            out.append({"kind": "وثيقة المتطلبات", "number": f'{by_id[s.scenario_id]["reference_no"]} / الإصدار {s.version_no}',
                        "name_ar": by_id[s.scenario_id]["name_ar"], "by": _v(names.get(s.approved_by)), "on": _d(on),
                        "reason": _v(s.self_appr_reason), "mode": SOD_AR.get(s.sod_mode, NA)})
    for c in pipeline.change_requests(ctx["db"], list(by_id)):
        on = pipeline.local_date(c.decided_at)
        if c.self_approved and _in_period(on, f):
            out.append({"kind": "طلب تعديل", "number": _v(c.request_no), "name_ar": by_id[c.scenario_id]["name_ar"],
                        "by": _v(names.get(c.decided_by)), "on": _d(on), "reason": _v(c.self_appr_reason),
                        "mode": SOD_AR.get(c.sod_mode, NA)})
    out.sort(key=lambda x: x["on"], reverse=True)
    cols = _cols(("kind", "النوع"), ("number", "الرقم"), ("name_ar", "السيناريو"), ("by", "المعتمد"),
                 ("on", "تاريخ الاعتماد"), ("reason", "سند الاعتماد الذاتي"), ("mode", "إعداد فصل المهام وقتها"))
    summary = [("الاعتمادات الذاتية", len(out))] + [
        (k, n) for k in ("طلب تصميم", "وثيقة المتطلبات", "طلب تعديل") if (n := sum(1 for x in out if x["kind"] == k))]
    return cols, out, summary


# ------------------------------------------------------------------ 6. status report for the requesting entity
def entity_status(ctx):
    from app.services.changes import STATUS
    f = ctx["filters"]
    all_rows = _rows(ctx, requesting_id=1, date_from=1, date_to=1, stage=1, request_priority_id=1)
    d = _process_data(ctx, all_rows)
    refs = pipeline._refs(ctx["db"])
    ent = f.get("requesting_id")
    pend = defaultdict(list)
    for p in d["phases"]:
        if not p["passed"] and p["planned_end"]:
            pend[(p["scenario_id"], p["change_req_id"])].append(p)
    srs = defaultdict(list)
    for s in d["srs"]:
        srs[(s.scenario_id, s.change_req_id)].append(s.status)
    out = []
    for r in all_rows:
        if r["origin"] != "request" or (ent and str(r["requesting_id"]) != str(ent)) \
                or r["stage"] == "cancelled" or not _in_period(r["request_date"], f):
            continue
        key = (r["id"], None)
        step, who = _next_request_step(r, srs[key], pend[key], d["acceptance"].get(key, []))
        nxt = min(pend[key], key=lambda p: p["planned_end"]) if pend[key] else None
        out.append({"entity": _v(r["requesting"]), "kind": "طلب تصميم", "number": r["reference_no"],
                    "name_ar": r["name_ar"], "status": r["stage_label"], "request_date": _d(r["request_date"]),
                    "desired_date": _d(r["desired_date"]),
                    "milestone": f'{nxt["name"]} ({nxt["planned_end"].isoformat()})' if nxt else NA,
                    "next_step": step, "who": who})
    by_id = {r["id"]: r for r in all_rows}
    for c in d["crs"]:
        if c.status == "cancelled" or not c.requesting_entity_id or (ent and str(c.requesting_entity_id) != str(ent)) \
                or not _in_period(pipeline.local_date(c.created_at), f):
            continue
        key = (c.scenario_id, c.id)
        step, who = _next_change_step(c, srs[key], pend[key], d["acceptance"].get(key, []))
        nxt = min(pend[key], key=lambda p: p["planned_end"]) if pend[key] else None
        out.append({"entity": _v(refs[c.requesting_entity_id].name_ar if c.requesting_entity_id in refs else None),
                    "kind": "طلب تعديل", "number": _v(c.request_no), "name_ar": by_id[c.scenario_id]["name_ar"],
                    "status": STATUS.get(c.status, c.status), "request_date": _d(pipeline.local_date(c.created_at)),
                    "desired_date": _d(c.target_date),
                    "milestone": f'{nxt["name"]} ({nxt["planned_end"].isoformat()})' if nxt else NA,
                    "next_step": step, "who": who})
    out.sort(key=lambda x: (x["entity"], x["kind"], x["number"]))
    cols = _cols(("entity", "الجهة الطالبة"), ("kind", "النوع"), ("number", "الرقم"), ("name_ar", "السيناريو"),
                 ("status", "المرحلة / الحالة"), ("request_date", "تاريخ الطلب"), ("desired_date", "التاريخ المرغوب"),
                 ("milestone", "الموعد القادم في الخطة"), ("next_step", "الخطوة التالية"), ("who", "الإجراء على"))
    return cols, out, [("الطلبات", len(out)), ("الجهات", len({x["entity"] for x in out})),
                       ("بانتظار إجراء من الجهة", sum(1 for x in out if x["who"] == ENTITY))]


def _next_phase(pending):
    return min(pending, key=lambda p: p["planned_end"]) if pending else None


def _next_request_step(r, srs_states, pending, acc):
    st = r["stage"]
    approved_srs = any(s in ("approved", "superseded") for s in srs_states)
    if st == "new_request":
        return "دراسة الطلب", DEPT
    if st == "under_study":
        return "قرار الطلب", DEPT
    if st == "deferred":
        return "مؤجل: استئناف الدراسة عند زوال سبب التأجيل", DEPT
    if st == "rejected":
        return "لا يوجد (رفض الطلب)", NA
    if st == "in_service":
        return "لا يوجد (سلم ودخل الخدمة)", NA
    if st == "acceptance":
        if acc and acc[-1].result in ACCEPTED:
            return "التسليم إلى القسم المستلم", DEPT
        return "اختبار القبول واعتماد نتيجته", ENTITY
    if "draft" in srs_states and not approved_srs:
        return "مراجعة وثيقة المتطلبات واعتمادها في اجتماع", ENTITY
    if st == "approved_for_execution":
        return "إعداد وثيقة المتطلبات والخطة وبدء التطوير", DEPT
    nxt = _next_phase(pending)
    if nxt:
        return f'إنجاز المرحلة واختبارها: {nxt["name"]}', DEPT
    return "اختبار القبول", ENTITY


def _next_change_step(c, srs_states, pending, acc):
    if c.status in ("proposed", "under_study"):
        return "دراسة الأثر والقرار", DEPT
    if c.status == "deferred":
        return "مؤجل", DEPT
    if c.status == "rejected":
        return "لا يوجد (رفض الطلب)", NA
    if c.status == "completed":
        return f"لا يوجد (أغلق بالإصدار {c.closed_version or NA})", NA
    approved_srs = any(s in ("approved", "superseded") for s in srs_states)
    if c.change_size == "major" and not approved_srs:
        return "مراجعة وثيقة المتطلبات المحدثة واعتمادها في اجتماع", ENTITY
    nxt = _next_phase(pending)
    if nxt:
        return f'إنجاز المرحلة واختبارها: {nxt["name"]}', DEPT
    if c.change_size == "major" and not (acc and acc[-1].result in ACCEPTED):
        return "اختبار القبول", ENTITY
    return "إغلاق الطلب وتحديث الإصدار", DEPT


BUILDERS = {"request_register": request_register, "development_progress": development_progress,
            "acceptance_handover": acceptance_handover, "change_register": change_register,
            "self_approvals": self_approvals, "entity_status": entity_status}
assert set(BUILDERS) == set(CODES)
