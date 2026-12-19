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
from app.models.scenario import Attachment, Scenario
from app.security.deps import CurrentUser
from app.services import analytics, kpis, pipeline
from app.services.analytics import UNSET
from app.services.changes import STATUS as CR_STATUS

ORIGIN_AR = {"request": "طلب تصميم جديد", "inventory": "سيناريو قائم (حصر)"}
DEV_TYPE_AR = {"internal": "داخلي", "external": "خارجي", "joint": "مشترك"}
DECISION_AR = {"approved": "معتمد", "rejected": "مرفوض", "deferred": "مؤجل", "cancelled": "ملغى"}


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
        "completeness": _avg([r.get("completeness") for r in rows]),
        "kpis": [kpis.kpi_out(k, kv.get(k.code), None, {}) for k in defs],
    }
