"""2.1.0: performance report of ONE scenario (owner's request 2026-12-19, team recommendations approved).

Order: decision summary, timeline (journey + plan phases + cost + estimated vs actual duration), usage, results and
impact, evaluation, change requests, documents / IP / handover, data completeness (annex). Every figure comes from
the scenario's own records; nothing is invented. Missing measurements are reported as "لم يتم القياس", not zero.
Scenarios entered by inventory (حصر) have no stage history: the timeline then shows their key dates only.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.development import ScenarioVersion
from app.models.evaluation import (
    EvaluationCriterionVersion, EvaluationScore, ImprovementOpportunity, ScenarioEvaluation, ScenarioGap,
    ScenarioRecommendation,
)
from app.models.lifecycle import ScenarioRequest, ScenarioStageHistory
from app.models.organization import Department, ReferenceData
from app.models.scenario import (
    Attachment, Scenario, ScenarioAdministrative, ScenarioImpactRecord, ScenarioResults, ScenarioUsageRecord,
)
from app.models.srs import SrsDocument
from app.models.tna import TnaDocument
from app.security.deps import CurrentUser
from app.services import access, analytics, completeness, pipeline
from app.services.changes import SOURCES as CR_SOURCES, STATUS as CR_STATUS
from app.services.improvements import RECOMMENDATION, SEVERITY

NOT_MEASURED = "لم يتم القياس"
DOC_STATUS = {"draft": "مسودة", "approved": "معتمد", "superseded": "إصدار سابق"}
HEALTH = {"good": "جيد", "watch": "يحتاج متابعة", "risk": "متعثر"}
CR_DECISION = {"approved": "معتمد", "rejected": "مرفوض", "deferred": "مؤجل"}
IMPACT_KIND = {"before": "قبل", "after": "بعد", "result": "نتيجة"}


def _f(v):
    return float(v) if v is not None else None


def _d(v):
    if v is None:
        return None
    return (v.date() if hasattr(v, "date") and not isinstance(v, date) else v).isoformat()


def _days(a, b):
    return (b - a).days if a and b else None


def build(db: Session, cu: CurrentUser, sid) -> dict:
    s = db.get(Scenario, sid)
    access.ensure_view(cu, s)
    refs = {x.id: x.name_ar for x in db.scalars(select(ReferenceData))}
    row = next((r for r in analytics.dataset(db, cu, include_requests=True, with_completeness=False)
                if r["id"] == s.id), {})
    prow = next((r for r in pipeline.scenarios(db, cu) if r["id"] == s.id), {})
    req = db.get(ScenarioRequest, s.id)
    today = analytics.today()

    # ---------------- timeline: stage history, plan phases, cost, duration
    hist = list(db.scalars(select(ScenarioStageHistory).where(ScenarioStageHistory.scenario_id == s.id)
                           .order_by(ScenarioStageHistory.occurred_at)))
    journey = []
    for i, h in enumerate(hist):
        start = pipeline.local_date(h.occurred_at)
        end = pipeline.local_date(hist[i + 1].occurred_at) if i + 1 < len(hist) else None
        journey.append({"stage": pipeline.STAGE_AR.get(h.to_stage, h.to_stage), "date": start.isoformat(),
                        "days": _days(start, end or today), "current": end is None})
    crs = pipeline.change_requests(db, [s.id])
    phases = pipeline.phases(db, [s.id], {c.id: c for c in crs}, {s.id: s.lifecycle_stage})
    acc = pipeline.effective_acceptance(pipeline.meetings(db, [s.id])).get((s.id, None), [])
    key_dates = [(lbl, v) for lbl, v in (("تاريخ الطلب", req.request_date if req else None),
                                         ("تاريخ القرار", pipeline.local_date(req.decided_at) if req and req.decided_at else None),
                                         ("بدء التطوير", s.dev_start_date), ("انتهاء التطوير", s.dev_end_date),
                                         ("أول تشغيل", s.first_run_date)) if v]
    hand = pipeline.handovers(db, [s.id])
    first_hand = hand[0].handover_date if hand else None
    start_d = (req.request_date if req and req.request_date else None) or s.dev_start_date
    end_d = first_hand or s.dev_end_date
    est_days = req.est_duration_days if req else None
    actual_days = _days(start_d, end_d)
    est_cost, act_cost = _f(row.get("estimated_cost")), _f(row.get("actual_cost"))
    adm = db.get(ScenarioAdministrative, s.id)

    # ---------------- usage, results, impact
    usage = list(db.scalars(select(ScenarioUsageRecord).where(ScenarioUsageRecord.scenario_id == s.id,
                                                              ScenarioUsageRecord.archived_at.is_(None))
                            .order_by(ScenarioUsageRecord.period_start)))
    res = db.get(ScenarioResults, s.id)
    impacts = list(db.scalars(select(ScenarioImpactRecord).where(ScenarioImpactRecord.scenario_id == s.id,
                                                                 ScenarioImpactRecord.archived_at.is_(None))
                              .order_by(ScenarioImpactRecord.measurement_date)))

    # ---------------- evaluation: current one, best criteria = strengths, gaps by severity
    ev = db.scalar(select(ScenarioEvaluation).where(ScenarioEvaluation.scenario_id == s.id,
                                                    ScenarioEvaluation.is_current.is_(True),
                                                    ScenarioEvaluation.archived_at.is_(None)))
    strengths = []
    if ev:
        sc = db.execute(select(EvaluationScore.score, EvaluationCriterionVersion.name_ar)
                        .join(EvaluationCriterionVersion, EvaluationCriterionVersion.id == EvaluationScore.criterion_version_id)
                        .where(EvaluationScore.evaluation_id == ev.id, EvaluationScore.score.is_not(None))
                        .order_by(EvaluationScore.score.desc(), EvaluationCriterionVersion.sort_order)).all()
        strengths = [{"criterion": n, "score": int(v)} for v, n in sc if v >= 4][:5]
    sev_order = {k: i for i, k in enumerate(SEVERITY)}
    gaps = sorted(db.scalars(select(ScenarioGap).where(ScenarioGap.scenario_id == s.id, ScenarioGap.archived_at.is_(None))),
                  key=lambda g: sev_order.get(g.severity, 9))
    rec = db.scalar(select(ScenarioRecommendation).where(ScenarioRecommendation.scenario_id == s.id,
                                                         ScenarioRecommendation.archived_at.is_(None))
                    .order_by(ScenarioRecommendation.created_at.desc()))

    # ---------------- documents, IP, handover
    def docs(model):
        return [{"version": d.version_no, "status": DOC_STATUS.get(d.status, d.status), "approved_on": _d(d.approved_at),
                 "self_approved": bool(getattr(d, "self_approved", False))}
                for d in db.scalars(select(model).where(model.scenario_id == s.id, model.archived_at.is_(None))
                                    .order_by(model.version_no.desc()))]
    ip_type = db.scalar(select(ReferenceData.id).where(ReferenceData.category == "document_type",
                                                      ReferenceData.code == "intellectual_property"))
    atts = list(db.scalars(select(Attachment).where(Attachment.scenario_id == s.id, Attachment.archived_at.is_(None))))
    ip_files = [a.original_name for a in atts if ip_type and a.document_type_id == ip_type]
    versions = list(db.scalars(select(ScenarioVersion).where(ScenarioVersion.scenario_id == s.id,
                                                             ScenarioVersion.archived_at.is_(None))
                               .order_by(ScenarioVersion.created_at.desc())))
    depts = {d.id: d.name_ar for d in db.scalars(select(Department))}

    comp = completeness.compute(db, s)

    # ---------------- decision summary (transparent rules, every note names its evidence)
    late = [p for p in phases if p["overdue"]]
    notes, health = [], "good"
    if late:
        health = "risk"
        notes.append(f"{len(late)} مرحلة تطوير متأخرة عن موعدها، أكثرها {max(p['days_late'] for p in late)} يومًا.")
    if acc and acc[-1].result == "rejected":
        health = "risk"
        notes.append("آخر اجتماع قبول انتهى بعدم الاعتماد.")
    serious = [g for g in gaps if g.severity in ("critical", "high")]
    if serious:
        health = "risk" if health == "risk" else "watch"
        notes.append(f"{len(serious)} فجوة بخطورة حرجة أو مرتفعة في التقييم.")
    open_cr = [c for c in crs if c.status in ("proposed", "under_study", "approved", "in_progress", "deferred")]
    if open_cr:
        health = "risk" if health == "risk" else "watch"
        notes.append(f"{len(open_cr)} طلب تعديل مفتوح.")
    if comp["overall_pct"] is not None and comp["overall_pct"] < 70:
        health = "risk" if health == "risk" else "watch"
        notes.append(f"اكتمال البيانات {comp['overall_pct']}% فقط.")
    if est_cost and act_cost and act_cost > est_cost:
        health = "risk" if health == "risk" else "watch"
        notes.append(f"التكلفة الفعلية تجاوزت التقديرية بنسبة {round((act_cost - est_cost) * 100 / est_cost)}%.")
    if est_days and actual_days and actual_days > est_days:
        notes.append(f"المدة الفعلية {actual_days} يومًا مقابل {est_days} يومًا مقدّرة.")
    if not ip_files:
        notes.append("لا توجد وثيقة ملكية فكرية مرفقة.")
    if ev and ev.result_pct is not None:
        notes.insert(0, f"نتيجة التقييم الحالي {ev.result_pct}%.")
    if not notes:
        notes.append("لا توجد ملاحظات: المراحل في موعدها ولا فجوات خطيرة أو طلبات مفتوحة.")

    return {
        "as_of": today.isoformat(),
        "scenario": {"id": str(s.id), "ref": s.reference_no, "name": s.name_ar, "name_en": s.name_en,
                     "origin": s.origin, "inventory": s.origin == "inventory",
                     "stage": pipeline.STAGE_AR.get(s.lifecycle_stage, s.lifecycle_stage),
                     "category": row.get("category"), "training_type": row.get("training_type"),
                     "virtual_type": row.get("virtual_type"), "technology": row.get("technology"),
                     "engine": row.get("engine"), "requesting": row.get("requesting") or prow.get("requesting"),
                     "status": row.get("status"), "year": row.get("dev_year")},
        "summary": {"health": health, "health_label": HEALTH[health], "notes": notes[:3], "all_notes": notes,
                    "recommendation": RECOMMENDATION.get(rec.recommendation) if rec else None,
                    "recommendation_why": rec.justification if rec else None,
                    "eval_pct": ev.result_pct if ev else None, "completeness": comp["overall_pct"],
                    "trainees": sum(u.trainees_count or 0 for u in usage), "ip": bool(ip_files)},
        "timeline": {
            "has_history": bool(hist), "journey": journey,
            "key_dates": [{"label": l, "date": v.isoformat()} for l, v in key_dates],
            "decision_days": prow.get("decision_days"),
            "phases": [{"name": p["name"], "planned_end": _d(p["planned_end"]), "actual_end": _d(p["actual_end"]),
                        "test": pipeline.TEST_AR.get(p["test_result"]) if p["test_result"] else None,
                        "on_time": p["on_time"], "overdue": p["overdue"], "days_late": p["days_late"],
                        "change": bool(p["change_req_id"])} for p in phases],
            "phase_tests": {"tested": sum(1 for p in phases if p["test_result"]),
                            "passed": sum(1 for p in phases if p["passed"])},
            "acceptance": [{"date": _d(m.meeting_date), "result": pipeline.RESULT_AR.get(m.result, m.result)} for m in acc],
            "first_acceptance_ok": (acc[0].result in pipeline.ACCEPTED) if acc else None,
            "est_days": est_days, "actual_days": actual_days,
            "est_cost": est_cost, "actual_cost": act_cost,
            "funding": getattr(adm, "funding_source", None) if adm else None,
        },
        "usage": {"records": [{"from": _d(u.period_start), "to": _d(u.period_end), "sessions": u.sessions_count,
                               "trainees": u.trainees_count, "hours": _f(u.training_hours), "location": u.location}
                              for u in usage],
                  "sessions": sum(u.sessions_count or 0 for u in usage) if usage else None,
                  "trainees": sum(u.trainees_count or 0 for u in usage) if usage else None,
                  "hours": round(sum(_f(u.training_hours) or 0 for u in usage), 1) if usage else None},
        "results": ({k: _f(getattr(res, k)) for k in ("pre_test_avg", "post_test_avg", "pass_rate", "objectives_rate",
                                                       "trainee_satisfaction", "trainer_satisfaction",
                                                       "beneficiary_satisfaction")}
                    | {"sample_size": res.sample_size, "measurement_date": _d(res.measurement_date),
                       "data_source": res.data_source, "field_results": res.field_results} if res else None),
        "impact": [{"kind": IMPACT_KIND.get(i.record_kind, i.record_kind), "description": i.description,
                    "value": _f(i.value_amount), "unit": i.value_unit, "date": _d(i.measurement_date)} for i in impacts],
        "evaluation": ({"no": ev.evaluation_no, "pct": ev.result_pct, "coverage": ev.coverage_pct,
                        "approved_on": _d(ev.approved_at), "next_review": _d(ev.next_review_date), "summary": ev.summary}
                       if ev else None),
        "strengths": strengths,
        "gaps": [{"description": g.description, "severity": SEVERITY.get(g.severity, g.severity),
                  "type": refs.get(g.gap_type_id)} for g in gaps],
        "changes": [{"no": c.request_no, "title": c.opportunity, "source": CR_SOURCES.get(c.source, c.source),
                     "status": CR_STATUS.get(c.status, c.status),
                     "decision": CR_DECISION.get(c.decision) if c.decision else None,
                     "est_days": c.est_duration_days, "closed_version": c.closed_version}
                    for c in crs if isinstance(c, ImprovementOpportunity)],
        "documents": {"srs": docs(SrsDocument), "tna": docs(TnaDocument), "ip_files": ip_files,
                      "ip_status": getattr(adm, "ip_status", None) if adm else None,
                      "attachments": len(atts)},
        "handovers": [{"date": _d(h.handover_date), "version": h.version_label, "dept": depts.get(h.receiving_dept_id),
                       "receiver": h.receiver_name,
                       "items": [n for f, n in (("item_package", "الحزمة"), ("item_op_guide", "دليل التشغيل"),
                                                ("item_trainer_guide", "دليل المدرب"), ("item_source_files", "الملفات المصدرية"))
                                 if getattr(h, f)] + ([h.item_other] if h.item_other else [])} for h in hand],
        "versions": [{"label": v.version_label, "date": _d(v.released_on), "summary": v.summary} for v in versions[:5]],
        "completeness": {"pct": comp["overall_pct"],
                         "sections": [{"label": v["label"], "pct": v["pct"]} for v in comp["sections"].values()],
                         "missing": [{"section": comp["sections"][m["section"]]["label"], "label": m["label"]}
                                     for m in comp["missing"]]},
        "not_measured": NOT_MEASURED,
    }


# ------------------------------------------------------------------ report parts (same blocks on screen and in Word)
TITLE = "تقرير أداء السيناريو"
SUBTITLE = "SCENARIO PERFORMANCE REPORT"


def _v(v, suffix="", empty="غير متوفر"):
    if v is None or v == "":
        return empty
    if isinstance(v, float):
        v = int(v) if v.is_integer() else round(v, 1)
    return f"{v:,}{suffix}" if isinstance(v, int) and not suffix.startswith("/") else f"{v}{suffix}"


def _date(v):
    return "/".join(reversed(v.split("-"))) if v else "—"


def parts(d: dict) -> list[dict]:
    sm, tl, sc = d["summary"], d["timeline"], d["scenario"]
    nm = d["not_measured"]
    money = lambda v: _v(v, " درهم") if v is not None else "غير متوفر"  # noqa: E731

    summary = [
        {"t": "kv", "rows": [["حالة السيناريو", sm["health_label"]],
                             ["التوصية المسجلة", sm["recommendation"] or "لا توجد توصية مسجلة"],
                             ["نتيجة التقييم الحالي", _v(sm["eval_pct"], "%", "لم يُقيَّم")],
                             ["اكتمال البيانات", _v(sm["completeness"], "%")],
                             ["الملكية الفكرية", "مرفقة" if sm["ip"] else "غير مرفقة"]]},
        {"t": "sec", "text": "أهم الملاحظات"},
        {"t": "box", "text": "\n".join(f"• {n}" for n in sm["all_notes"])},
    ]
    if sm["recommendation_why"]:
        summary += [{"t": "sec", "text": "مبرر التوصية"}, {"t": "box", "text": sm["recommendation_why"]}]

    timeline = []
    if tl["has_history"]:
        timeline += [{"t": "sec", "text": "رحلة السيناريو"},
                     {"t": "grid", "heads": ["المرحلة", "تاريخ الدخول", "المدة بالأيام"],
                      "rows": [[j["stage"] + (" (الحالية)" if j["current"] else ""), _date(j["date"]), _v(j["days"])]
                               for j in tl["journey"]], "text": ""}]
    else:
        timeline.append({"t": "note", "text": "سيناريو محصور: أُدخل في النظام بعد تنفيذه، فلا يوجد له سجل مراحل. "
                                              "تظهر تواريخه الأساسية فقط."})
    timeline += [{"t": "sec", "text": "التواريخ الأساسية"},
                 {"t": "grid", "heads": ["البند", "التاريخ"],
                  "rows": [[k["label"], _date(k["date"])] for k in tl["key_dates"]], "text": "لا توجد تواريخ مسجلة."},
                 {"t": "sec", "text": "المدة والتكلفة"},
                 {"t": "kv", "rows": [
                     ["المدة المقدّرة في الدراسة", _v(tl["est_days"], " يومًا")],
                     ["المدة الفعلية (من الطلب أو بدء التطوير حتى التسليم أو الانتهاء)", _v(tl["actual_days"], " يومًا")],
                     ["مدة القرار", _v(tl["decision_days"], " يومًا")],
                     ["التكلفة التقديرية", money(tl["est_cost"])], ["التكلفة الفعلية", money(tl["actual_cost"])],
                     ["مصدر التمويل", tl["funding"] or "غير متوفر"]]}]
    if tl["phases"]:
        state = lambda p: "done" if p["test"] and not p["overdue"] and p["actual_end"] else ("late" if p["overdue"] else "planned")  # noqa: E731
        timeline += [{"t": "sec", "text": "مراحل خطة التطوير"},
                     {"t": "gantt", "rows": [[p["name"], p["planned_end"] or "", p["actual_end"] or p["planned_end"] or "", state(p)]
                                            for p in tl["phases"]]},
                     {"t": "grid", "heads": ["المرحلة", "التسليم المخطط", "التسليم الفعلي", "نتيجة الاختبار", "في موعدها", "أيام التأخير"],
                      "rows": [[p["name"] + (" (تعديل)" if p["change"] else ""), _date(p["planned_end"]), _date(p["actual_end"]),
                                p["test"] or "لم يُختبر", "نعم" if p["on_time"] else ("متأخرة" if p["overdue"] else "—"),
                                _v(p["days_late"], empty="—")] for p in tl["phases"]], "text": ""},
                     {"t": "kv", "rows": [["مراحل مختبرة", f"{tl['phase_tests']['tested']} من {len(tl['phases'])}"],
                                          ["مراحل ناجحة", _v(tl["phase_tests"]["passed"])]]}]
    else:
        timeline.append({"t": "note", "text": "لا توجد خطة تطوير مسجلة لهذا السيناريو."})
    timeline += [{"t": "sec", "text": "اختبار القبول"},
                 {"t": "grid", "heads": ["تاريخ الاجتماع", "النتيجة"],
                  "rows": [[_date(a["date"]), a["result"]] for a in tl["acceptance"]], "text": "لا توجد اجتماعات قبول مغلقة."},
                 {"t": "kv", "rows": [["القبول من أول اجتماع", "غير متوفر" if tl["first_acceptance_ok"] is None
                                       else ("نعم" if tl["first_acceptance_ok"] else "لا")]]}]

    u, r = d["usage"], d["results"]
    results = [{"t": "sec", "text": "الاستخدام"},
               {"t": "kv", "rows": [["الجلسات", _v(u["sessions"], empty=nm)], ["المتدربون", _v(u["trainees"], empty=nm)],
                                    ["ساعات التدريب", _v(u["hours"], empty=nm)]]},
               {"t": "grid", "heads": ["من", "إلى", "الجلسات", "المتدربون", "الساعات", "الموقع"],
                "rows": [[_date(x["from"]), _date(x["to"]), _v(x["sessions"], empty="—"), _v(x["trainees"], empty="—"),
                          _v(x["hours"], empty="—"), x["location"] or "—"] for x in u["records"]],
                "text": "لا توجد سجلات استخدام."},
               {"t": "sec", "text": "النتائج"}]
    if r:
        results += [{"t": "kv", "rows": [
            ["متوسط الاختبار القبلي", _v(r["pre_test_avg"], empty=nm)], ["متوسط الاختبار البعدي", _v(r["post_test_avg"], empty=nm)],
            ["نسبة الاجتياز", _v(r["pass_rate"], "%", nm)], ["نسبة تحقق الأهداف", _v(r["objectives_rate"], "%", nm)],
            ["رضا المتدربين", _v(r["trainee_satisfaction"], empty=nm)], ["رضا المدربين", _v(r["trainer_satisfaction"], empty=nm)],
            ["رضا الجهة", _v(r["beneficiary_satisfaction"], empty=nm)],
            ["حجم العينة", _v(r["sample_size"], empty="—")], ["تاريخ القياس", _date(r["measurement_date"])],
            ["مصدر البيانات", r["data_source"] or "—"]]}]
        if r["field_results"]:
            results += [{"t": "box", "text": r["field_results"]}]
    else:
        results.append({"t": "note", "text": nm})
    results += [{"t": "sec", "text": "سجلات الأثر"},
                {"t": "grid", "heads": ["النوع", "الوصف", "القيمة", "التاريخ"],
                 "rows": [[i["kind"], i["description"], _v(i["value"], f" {i['unit'] or ''}".rstrip(), "—"), _date(i["date"])]
                          for i in d["impact"]], "text": "لا توجد سجلات أثر."}]

    ev = d["evaluation"]
    evaluation = ([{"t": "kv", "rows": [["رقم التقييم", ev["no"]], ["النتيجة", _v(ev["pct"], "%")],
                                        ["التغطية", _v(ev["coverage"], "%")], ["تاريخ الاعتماد", _date(ev["approved_on"])],
                                        ["المراجعة القادمة", _date(ev["next_review"])]]}]
                  + ([{"t": "box", "text": ev["summary"]}] if ev["summary"] else [])
                  if ev else [{"t": "note", "text": "لا يوجد تقييم حالي لهذا السيناريو."}])
    evaluation += [{"t": "sec", "text": "نقاط القوة (أعلى المعايير درجة)"},
                   {"t": "grid", "heads": ["المعيار", "الدرجة من 5"],
                    "rows": [[x["criterion"], str(x["score"])] for x in d["strengths"]], "text": "لا توجد معايير بدرجة 4 أو أكثر."},
                   {"t": "sec", "text": "الفجوات (من الأخطر)"},
                   {"t": "grid", "heads": ["الفجوة", "النوع", "الخطورة"],
                    "rows": [[g["description"], g["type"] or "—", g["severity"]] for g in d["gaps"]], "text": "لا توجد فجوات مسجلة."}]

    changes = [{"t": "grid", "heads": ["الرقم", "الطلب", "المصدر", "الحالة", "القرار", "الأيام المقدرة"],
                "rows": [[c["no"] or "—", c["title"], c["source"], c["status"], c["decision"] or "—", _v(c["est_days"], empty="—")]
                         for c in d["changes"]], "text": "لا توجد طلبات تعديل."}]

    dc = d["documents"]
    doc_rows = lambda lst: [[f"الإصدار {x['version']}", x["status"], _date(x["approved_on"]),  # noqa: E731
                             "نعم" if x["self_approved"] else "—"] for x in lst]
    documents = [{"t": "sec", "text": "وثيقة المتطلبات (SRS)"},
                 {"t": "grid", "heads": ["الإصدار", "الحالة", "تاريخ الاعتماد", "اعتماد ذاتي"], "rows": doc_rows(dc["srs"]),
                  "text": "لا توجد وثيقة متطلبات."},
                 {"t": "sec", "text": "وثيقة تحليل الاحتياج التدريبي"},
                 {"t": "grid", "heads": ["الإصدار", "الحالة", "تاريخ الاعتماد", "اعتماد ذاتي"], "rows": doc_rows(dc["tna"]),
                  "text": "لا توجد وثيقة احتياج تدريبي."},
                 {"t": "sec", "text": "الملكية الفكرية"},
                 {"t": "kv", "rows": [["المرفق", "، ".join(dc["ip_files"]) if dc["ip_files"] else "غير مرفق"],
                                      ["حالة الملكية الفكرية في البطاقة", dc["ip_status"] or "—"],
                                      ["عدد المرفقات الكلي", _v(dc["attachments"])]]},
                 {"t": "sec", "text": "التسليم"},
                 {"t": "grid", "heads": ["التاريخ", "الإصدار", "الجهة المستلمة", "المستلم", "بنود التسليم"],
                  "rows": [[_date(h["date"]), h["version"], h["dept"] or "—", h["receiver"], "، ".join(h["items"]) or "—"]
                           for h in d["handovers"]], "text": "لم يُسلَّم بعد."},
                 {"t": "sec", "text": "آخر الإصدارات"},
                 {"t": "grid", "heads": ["الإصدار", "التاريخ", "الملخص"],
                  "rows": [[v["label"], _date(v["date"]), v["summary"] or "—"] for v in d["versions"]], "text": "لا توجد إصدارات مسجلة."}]

    cp = d["completeness"]
    annex = [{"t": "kv", "rows": [["نسبة الاكتمال", _v(cp["pct"], "%")]] + [[x["label"], _v(x["pct"], "%", "—")] for x in cp["sections"]]},
             {"t": "sec", "text": "الحقول الناقصة"},
             {"t": "grid", "heads": ["القسم", "الحقل"], "rows": [[m["section"], m["label"]] for m in cp["missing"]],
              "text": "لا توجد حقول ناقصة."}]

    _ = sc
    return [{"title": "الخلاصة والقرار", "blocks": summary},
            {"title": "الخط الزمني والتكلفة", "blocks": timeline},
            {"title": "الاستخدام والنتائج والأثر", "blocks": results},
            {"title": "التقييم", "blocks": evaluation},
            {"title": "طلبات التعديل", "blocks": changes},
            {"title": "الوثائق والملكية الفكرية والتسليم", "blocks": documents},
            {"title": "ملحق: اكتمال البيانات", "blocks": annex}]


def word(db: Session, d: dict) -> bytes:
    from app.services import dossier_export as DX
    from app.services.customization import print_config
    from app.services.srs_export import _month
    from app.services.srs_template import doc_settings

    cfg, pc = doc_settings(db), print_config(db)
    tpl = {"org_name": cfg["srs_org_name"], "center_name": cfg["srs_center_name"], "dept_name": cfg["srs_dept_name"],
           "print": {k: pc[k] for k in ("colors", "org_position", "show_center", "footer_text")}}
    sc = d["scenario"]
    rows = [("رقم السيناريو", sc["ref"]), ("الجهة الطالبة", sc["requesting"] or "—"),
            ("حالة السيناريو", d["summary"]["health_label"]), ("تاريخ إعداد التقرير", _date(d["as_of"]))]
    return DX.build(db, scenario={"reference_no": sc["ref"], "name_ar": sc["name"], "name_en": sc["name_en"]},
                    tpl=tpl, cover_rows=rows, parts=parts(d), srs_info=None, month=_month(d["as_of"]),
                    tag=TITLE, subtitle=SUBTITLE, toc=False)
