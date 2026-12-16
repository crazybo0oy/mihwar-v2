"""Gaps, improvement opportunities and final recommendations (tab 9 and the improvements module)."""
from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.models.base import utcnow
from app.models.evaluation import (
    EvaluationCriterion, EvaluationCriterionVersion, ImprovementOpportunity, ScenarioGap, ScenarioRecommendation,
)
from app.models.identity import User
from app.models.organization import ReferenceData
from app.models.scenario import Attachment, Scenario
from app.security.deps import CurrentUser
from app.services import access, audit
from app.services.notifications import notify

SEVERITY = {"critical": "حرجة", "high": "مرتفعة", "medium": "متوسطة", "low": "منخفضة"}
STATUS = {"proposed": "مقترحة", "approved": "معتمدة للتنفيذ", "in_progress": "قيد التنفيذ", "completed": "منفذة",
          "deferred": "مؤجلة", "cancelled": "ملغاة"}
OPEN_STATUSES = ("proposed", "approved", "in_progress", "deferred")
RECOMMENDATION = {
    "continue": "الاستمرار بالتشغيل", "update_content": "تحديث المحتوى التدريبي",
    "improve_design": "تطوير التصميم التعليمي", "improve_technical": "تطوير الجوانب الفنية",
    "redevelop": "إعادة تطوير السيناريو بالكامل", "merge": "دمج السيناريو مع سيناريو آخر",
    "retire": "إيقاف السيناريو", "further_study": "إجراء دراسة إضافية",
}


def _today():
    from app.services.workflow import today_local
    return today_local()


def _label(s: Scenario) -> str:
    return f"{s.reference_no} – {s.name_ar}"


def can_manage(cu: CurrentUser, s: Scenario) -> bool:
    return cu.has("improvements.manage") and access.can_view(cu, s) and s.archived_at is None


def _ensure_manage(cu: CurrentUser, s: Scenario) -> None:
    access.ensure_view(cu, s)
    if s.archived_at is not None:
        raise Forbidden("لا يمكن التعديل على سيناريو مؤرشف. استعده أولا.")
    if not cu.has("improvements.manage"):
        raise Forbidden("ليست لديك صلاحية إدارة الفجوات وفرص التحسين.")


def _check_version(obj, version: int) -> None:
    if obj.version != version:
        raise Conflict("عدّل مستخدم آخر هذا السجل. حدّث الصفحة وأعد المحاولة.", code="version_conflict")


def _ref(db: Session, category: str, ref_id, current=None) -> ReferenceData:
    r = db.get(ReferenceData, ref_id) if ref_id else None
    if r is None or r.category != category or (not r.is_active and ref_id != current):
        raise AppError("قيمة غير صالحة في القائمة المرجعية.", code="validation_error", status_code=422)
    return r


def _invalid(msg: str):
    return AppError(msg, code="validation_error", status_code=422)


# ------------------------------------------------------------------ gaps
def _gap_values(db: Session, s: Scenario, data, current: ScenarioGap | None = None) -> dict:
    vals = data.model_dump(exclude={"version"})
    _ref(db, "gap_type", vals["gap_type_id"], current.gap_type_id if current else None)
    if vals.get("criterion_id") and db.get(EvaluationCriterion, vals["criterion_id"]) is None:
        raise _invalid("معيار التقييم المرتبط غير موجود.")
    return vals


def add_gap(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None, *, demo=False) -> ScenarioGap:
    _ensure_manage(cu, s)
    g = ScenarioGap(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, is_demo=demo, **_gap_values(db, s, data))
    db.add(g)
    db.flush()
    audit.record(db, "create", user=cu.user, entity_type="gap", entity_id=g.id, entity_label=_label(s), ip=ip,
                 changes={"description": {"from": None, "to": g.description[:200]},
                          "severity": {"from": None, "to": g.severity}})
    db.commit()
    return g


def _own(db: Session, model, obj_id, s: Scenario):
    obj = db.get(model, obj_id)
    if obj is None or obj.scenario_id != s.id or obj.archived_at is not None:
        raise NotFound("السجل غير موجود.")
    return obj


def update_gap(db: Session, s: Scenario, gap_id, data, cu: CurrentUser, ip: str | None) -> ScenarioGap:
    _ensure_manage(cu, s)
    g = _own(db, ScenarioGap, gap_id, s)
    _check_version(g, data.version)
    vals = _gap_values(db, s, data, g)
    before = {k: getattr(g, k) for k in vals}
    for k, v in vals.items():
        setattr(g, k, v)
    g.updated_by = cu.id
    db.flush()
    audit.record(db, "update", user=cu.user, entity_type="gap", entity_id=g.id, entity_label=_label(s), ip=ip,
                 changes=audit.diff({k: str(v) if v is not None else None for k, v in before.items()},
                                    {k: str(v) if v is not None else None for k, v in vals.items()}))
    db.commit()
    return g


def archive_gap(db: Session, s: Scenario, gap_id, version: int, cu: CurrentUser, ip: str | None) -> None:
    _ensure_manage(cu, s)
    g = _own(db, ScenarioGap, gap_id, s)
    _check_version(g, version)
    linked = db.scalar(select(func.count()).select_from(ImprovementOpportunity).where(
        ImprovementOpportunity.gap_id == g.id, ImprovementOpportunity.archived_at.is_(None))) or 0
    if linked:
        raise Conflict(f"ترتبط بهذه الفجوة {linked} من فرص التحسين. احذفها أو اربطها بفجوة أخرى أولا.",
                       code="gap_in_use")
    g.archived_at, g.archived_by, g.updated_by = utcnow(), cu.id, cu.id
    db.flush()
    audit.record(db, "archive", user=cu.user, entity_type="gap", entity_id=g.id, entity_label=_label(s), ip=ip)
    db.commit()


# ------------------------------------------------------------------ opportunities
def _opp_values(db: Session, s: Scenario, data, current: ImprovementOpportunity | None = None) -> dict:
    vals = data.model_dump(exclude={"version"})
    _ref(db, "priority", vals["priority_id"], current.priority_id if current else None)
    if vals.get("gap_id"):
        _own(db, ScenarioGap, vals["gap_id"], s)
    if vals.get("attachment_id"):
        a = db.get(Attachment, vals["attachment_id"])
        if a is None or a.scenario_id != s.id or a.archived_at is not None:
            raise _invalid("المرفق المختار غير موجود في مرفقات هذا السيناريو.")
    if vals["status"] == "completed":
        if not (vals.get("outcome") or "").strip():
            raise _invalid("اكتب نتائج تنفيذ التحسين قبل تحديد الحالة \"منفذة\".")
        vals["completed_on"] = vals.get("completed_on") or (current.completed_on if current else None) or _today()
    else:
        vals["completed_on"] = None
    return vals


def _maybe_urgent(db: Session, s: Scenario, o: ImprovementOpportunity, cu: CurrentUser) -> None:
    pr = db.get(ReferenceData, o.priority_id)
    if pr.code != "urgent" or o.urgent_sent_at is not None or o.status in ("completed", "cancelled"):
        return
    from app.services.workflow import users_with
    for u in users_with(db, "improvements.manage"):
        if u.id != cu.id:
            notify(db, u.id, "improvement_urgent", "فرصة تحسين عاجلة: " + s.name_ar[:150], o.opportunity[:300],
                   link=f"#/scenario?id={s.id}&tab=improvements", entity_type="improvement", entity_id=o.id)
    o.urgent_sent_at = utcnow()


def add_opportunity(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None, *, demo=False):
    _ensure_manage(cu, s)
    o = ImprovementOpportunity(scenario_id=s.id, created_by=cu.id, updated_by=cu.id, is_demo=demo,
                               **_opp_values(db, s, data))
    db.add(o)
    db.flush()
    _maybe_urgent(db, s, o, cu)
    audit.record(db, "create", user=cu.user, entity_type="improvement", entity_id=o.id, entity_label=_label(s),
                 ip=ip, changes={"opportunity": {"from": None, "to": o.opportunity[:200]},
                                 "status": {"from": None, "to": o.status}})
    db.commit()
    return o


def update_opportunity(db: Session, s: Scenario, opp_id, data, cu: CurrentUser, ip: str | None):
    _ensure_manage(cu, s)
    o = _own(db, ImprovementOpportunity, opp_id, s)
    _check_version(o, data.version)
    vals = _opp_values(db, s, data, o)
    before = {k: getattr(o, k) for k in vals}
    for k, v in vals.items():
        setattr(o, k, v)
    o.updated_by = cu.id
    db.flush()
    _maybe_urgent(db, s, o, cu)
    audit.record(db, "update", user=cu.user, entity_type="improvement", entity_id=o.id, entity_label=_label(s),
                 ip=ip, changes=audit.diff({k: str(v) if v is not None else None for k, v in before.items()},
                                           {k: str(v) if v is not None else None for k, v in vals.items()}))
    db.commit()
    return o


def archive_opportunity(db: Session, s: Scenario, opp_id, version: int, cu: CurrentUser, ip: str | None) -> None:
    _ensure_manage(cu, s)
    o = _own(db, ImprovementOpportunity, opp_id, s)
    _check_version(o, version)
    o.archived_at, o.archived_by, o.updated_by = utcnow(), cu.id, cu.id
    db.flush()
    audit.record(db, "archive", user=cu.user, entity_type="improvement", entity_id=o.id, entity_label=_label(s),
                 ip=ip)
    db.commit()


# ------------------------------------------------------------------ recommendation
def current_recommendation(db: Session, scenario_id) -> ScenarioRecommendation | None:
    return db.scalar(select(ScenarioRecommendation).where(ScenarioRecommendation.scenario_id == scenario_id,
                                                          ScenarioRecommendation.archived_at.is_(None)))


def set_recommendation(db: Session, s: Scenario, data, cu: CurrentUser, ip: str | None, *, demo=False):
    _ensure_manage(cu, s)
    db.execute(select(Scenario.id).where(Scenario.id == s.id).with_for_update())
    cur = current_recommendation(db, s.id)
    if (cur.version if cur else None) != data.current_version:
        raise Conflict("سجل مستخدم آخر توصية لهذا السيناريو. حدّث الصفحة وأعد المحاولة.", code="version_conflict")
    _ref(db, "priority", data.priority_id, cur.priority_id if cur else None)
    if data.recommendation == "merge":
        if not data.merge_with_id:
            raise _invalid("اختر السيناريو الذي سيدمج معه.")
        other = db.get(Scenario, data.merge_with_id)
        if other is None or other.id == s.id or other.archived_at is not None or not access.can_view(cu, other):
            raise _invalid("السيناريو المختار للدمج غير صالح.")
    now = utcnow()
    if cur:
        cur.archived_at, cur.archived_by = now, cu.id
    r = ScenarioRecommendation(scenario_id=s.id, recommendation=data.recommendation, priority_id=data.priority_id,
                               merge_with_id=data.merge_with_id if data.recommendation == "merge" else None,
                               justification=data.justification, created_by=cu.id, updated_by=cu.id, is_demo=demo)
    db.add(r)
    db.flush()
    audit.record(db, "update" if cur else "create", user=cu.user, entity_type="recommendation", entity_id=r.id,
                 entity_label=_label(s), ip=ip,
                 changes={"recommendation": {"from": cur.recommendation if cur else None, "to": r.recommendation}})
    db.commit()
    return r


# ------------------------------------------------------------------ output
def _names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}


def _refs(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    return {r.id: r for r in db.scalars(select(ReferenceData).where(ReferenceData.id.in_(ids)))} if ids else {}


def _criterion_names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    rows = db.execute(select(EvaluationCriterionVersion.criterion_id, EvaluationCriterionVersion.name_ar)
                      .where(EvaluationCriterionVersion.criterion_id.in_(ids))
                      .order_by(EvaluationCriterionVersion.set_no)).all()
    return {cid: name for cid, name in rows}  # latest wording wins


def gap_out(g: ScenarioGap, refs, crit, names) -> dict:
    return {"id": str(g.id), "gap_type_id": str(g.gap_type_id), "gap_type": refs[g.gap_type_id].name_ar,
            "criterion_id": str(g.criterion_id) if g.criterion_id else None, "criterion": crit.get(g.criterion_id),
            "description": g.description, "cause": g.cause, "impact": g.impact, "severity": g.severity,
            "severity_label": SEVERITY[g.severity], "version": g.version, "is_demo": g.is_demo,
            "updated_at": g.updated_at.isoformat(), "updated_by_name": names.get(g.updated_by)}


def opp_out(o: ImprovementOpportunity, refs, gaps, names, attachments, today) -> dict:
    pr = refs[o.priority_id]
    return {"id": str(o.id), "gap_id": str(o.gap_id) if o.gap_id else None, "gap": gaps.get(o.gap_id),
            "opportunity": o.opportunity, "proposed_action": o.proposed_action, "priority_id": str(o.priority_id),
            "priority": pr.name_ar, "priority_code": pr.code, "responsible": o.responsible,
            "target_date": o.target_date.isoformat() if o.target_date else None,
            "estimated_cost": float(o.estimated_cost) if o.estimated_cost is not None else None,
            "resources": o.resources, "status": o.status, "status_label": STATUS[o.status], "outcome": o.outcome,
            "evidence": o.evidence, "attachment_id": str(o.attachment_id) if o.attachment_id else None,
            "attachment_name": attachments.get(o.attachment_id),
            "completed_on": o.completed_on.isoformat() if o.completed_on else None,
            "overdue": bool(o.target_date and o.target_date < today and o.status in OPEN_STATUSES),
            "version": o.version, "is_demo": o.is_demo, "updated_at": o.updated_at.isoformat(),
            "updated_by_name": names.get(o.updated_by)}


def rec_out(db: Session, r: ScenarioRecommendation, refs, names) -> dict:
    other = db.get(Scenario, r.merge_with_id) if r.merge_with_id else None
    return {"id": str(r.id), "recommendation": r.recommendation, "label": RECOMMENDATION[r.recommendation],
            "priority_id": str(r.priority_id), "priority": refs[r.priority_id].name_ar,
            "priority_code": refs[r.priority_id].code,
            "merge_with_id": str(r.merge_with_id) if r.merge_with_id else None,
            "merge_with": _label(other) if other else None, "justification": r.justification,
            "version": r.version, "created_at": r.created_at.isoformat(), "created_by_name": names.get(r.created_by),
            "archived_at": r.archived_at.isoformat() if r.archived_at else None}


def scenario_improvements(db: Session, s: Scenario, cu: CurrentUser) -> dict:
    gaps = list(db.scalars(select(ScenarioGap).where(ScenarioGap.scenario_id == s.id, ScenarioGap.archived_at.is_(None))
                           .order_by(ScenarioGap.created_at)))
    opps = list(db.scalars(select(ImprovementOpportunity).where(
        ImprovementOpportunity.scenario_id == s.id, ImprovementOpportunity.archived_at.is_(None))
        .order_by(ImprovementOpportunity.created_at)))
    recs = list(db.scalars(select(ScenarioRecommendation).where(ScenarioRecommendation.scenario_id == s.id)
                           .order_by(ScenarioRecommendation.created_at.desc())))
    refs = _refs(db, [g.gap_type_id for g in gaps] + [o.priority_id for o in opps] + [r.priority_id for r in recs])
    names = _names(db, [x.updated_by for x in gaps + opps] + [r.created_by for r in recs])
    crit = _criterion_names(db, [g.criterion_id for g in gaps])
    gap_labels = {g.id: g.description[:80] for g in gaps}
    att = {a.id: a.original_name for a in db.scalars(select(Attachment).where(
        Attachment.id.in_({o.attachment_id for o in opps if o.attachment_id})))} if any(
        o.attachment_id for o in opps) else {}
    today = _today()
    current = next((r for r in recs if r.archived_at is None), None)
    return {
        "gaps": [gap_out(g, refs, crit, names) for g in gaps],
        "opportunities": [opp_out(o, refs, gap_labels, names, att, today) for o in opps],
        "recommendation": rec_out(db, current, refs, names) if current else None,
        "recommendation_history": [rec_out(db, r, refs, names) for r in recs if r.archived_at is not None],
        "can_manage": can_manage(cu, s),
        "severities": SEVERITY, "statuses": STATUS, "recommendations": RECOMMENDATION,
    }


# ------------------------------------------------------------------ module lists
def list_opportunities(db: Session, cu: CurrentUser, *, q=None, priority_id=None, status=None, gap_type_id=None,
                       view=None, sort="priority", page=1, page_size=20) -> dict:
    from app.services.scenarios import normalize
    Pr = aliased(ReferenceData)
    Gt = aliased(ReferenceData)
    today = _today()
    qy = (select(ImprovementOpportunity, Scenario, Pr, ScenarioGap, Gt)
          .join(Scenario, Scenario.id == ImprovementOpportunity.scenario_id)
          .join(Pr, Pr.id == ImprovementOpportunity.priority_id)
          .outerjoin(ScenarioGap, ScenarioGap.id == ImprovementOpportunity.gap_id)
          .outerjoin(Gt, Gt.id == ScenarioGap.gap_type_id)
          .where(ImprovementOpportunity.archived_at.is_(None), Scenario.archived_at.is_(None),
                 access.visibility_filter(cu)))
    if q:
        for term in normalize(q).split()[:8]:
            qy = qy.where(or_(Scenario.search_text.like(f"%{term}%"),
                              func.lower(Scenario.reference_no).like(f"%{term}%"),
                              ImprovementOpportunity.opportunity.ilike(f"%{term}%")))
    if priority_id:
        qy = qy.where(ImprovementOpportunity.priority_id == priority_id)
    if status:
        qy = qy.where(ImprovementOpportunity.status == status)
    if gap_type_id:
        qy = qy.where(ScenarioGap.gap_type_id == gap_type_id)
    if view == "open":
        qy = qy.where(ImprovementOpportunity.status.in_(OPEN_STATUSES))
    elif view == "overdue":
        qy = qy.where(ImprovementOpportunity.status.in_(OPEN_STATUSES), ImprovementOpportunity.target_date < today)
    elif view == "urgent":
        qy = qy.where(Pr.code == "urgent", ImprovementOpportunity.status.in_(OPEN_STATUSES))
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    sorts = {"priority": Pr.sort_order, "target": ImprovementOpportunity.target_date,
             "reference_no": Scenario.reference_no, "updated": ImprovementOpportunity.updated_at,
             "status": ImprovementOpportunity.status}
    col = sorts.get(sort.lstrip("-"), Pr.sort_order)
    order = col.desc().nulls_last() if sort.startswith("-") else col.asc().nulls_last()
    rows = db.execute(qy.order_by(order, ImprovementOpportunity.target_date.asc().nulls_last(), Scenario.reference_no)
                      .offset((page - 1) * page_size).limit(page_size)).all()
    names = _names(db, [o.updated_by for o, *_ in rows])
    items = []
    for o, s, pr, g, gt in rows:
        d = opp_out(o, {o.priority_id: pr}, {g.id: g.description[:80]} if g else {}, names, {}, today)
        d.update(scenario_id=str(s.id), reference_no=s.reference_no, scenario_name=s.name_ar,
                 gap_type=gt.name_ar if gt else None, gap_severity=SEVERITY[g.severity] if g else None)
        items.append(d)
    # counters over everything the user can see (not just the current filter)
    vis = (select(ImprovementOpportunity.status, Pr.code, ImprovementOpportunity.target_date)
           .join(Scenario, Scenario.id == ImprovementOpportunity.scenario_id)
           .join(Pr, Pr.id == ImprovementOpportunity.priority_id)
           .where(ImprovementOpportunity.archived_at.is_(None), Scenario.archived_at.is_(None),
                  access.visibility_filter(cu)))
    allrows = db.execute(vis).all()
    counts = {
        "all": len(allrows),
        "open": sum(1 for st, *_ in allrows if st in OPEN_STATUSES),
        "overdue": sum(1 for st, _, t in allrows if st in OPEN_STATUSES and t and t < today),
        "urgent": sum(1 for st, code, _ in allrows if st in OPEN_STATUSES and code == "urgent"),
        "completed": sum(1 for st, *_ in allrows if st == "completed"),
    }
    return {"items": items, "total": total, "page": page, "page_size": page_size, "counts": counts}


def list_gaps(db: Session, cu: CurrentUser, *, q=None, gap_type_id=None, severity=None, page=1, page_size=20) -> dict:
    from app.services.scenarios import normalize
    Gt = aliased(ReferenceData)
    qy = (select(ScenarioGap, Scenario, Gt).join(Scenario, Scenario.id == ScenarioGap.scenario_id)
          .join(Gt, Gt.id == ScenarioGap.gap_type_id)
          .where(ScenarioGap.archived_at.is_(None), Scenario.archived_at.is_(None), access.visibility_filter(cu)))
    if q:
        for term in normalize(q).split()[:8]:
            qy = qy.where(or_(Scenario.search_text.like(f"%{term}%"),
                              func.lower(Scenario.reference_no).like(f"%{term}%"),
                              ScenarioGap.description.ilike(f"%{term}%")))
    if gap_type_id:
        qy = qy.where(ScenarioGap.gap_type_id == gap_type_id)
    if severity:
        qy = qy.where(ScenarioGap.severity == severity)
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    sev_order = {k: i for i, k in enumerate(SEVERITY)}
    rows = db.execute(qy.order_by(Scenario.reference_no, ScenarioGap.created_at)
                      .offset((page - 1) * page_size).limit(page_size)).all()
    opp_counts = dict(db.execute(select(ImprovementOpportunity.gap_id, func.count()).where(
        ImprovementOpportunity.gap_id.in_([g.id for g, *_ in rows]), ImprovementOpportunity.archived_at.is_(None))
        .group_by(ImprovementOpportunity.gap_id)).all()) if rows else {}
    crit = _criterion_names(db, [g.criterion_id for g, *_ in rows])
    items = []
    for g, s, gt in rows:
        d = gap_out(g, {g.gap_type_id: gt}, crit, {})
        d.update(scenario_id=str(s.id), reference_no=s.reference_no, scenario_name=s.name_ar,
                 opportunities=opp_counts.get(g.id, 0), severity_rank=sev_order[g.severity])
        items.append(d)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def list_recommendations(db: Session, cu: CurrentUser, *, recommendation=None, priority_id=None, q=None,
                         page=1, page_size=20) -> dict:
    from app.services.scenarios import normalize
    Pr = aliased(ReferenceData)
    qy = (select(ScenarioRecommendation, Scenario, Pr).join(Scenario, Scenario.id == ScenarioRecommendation.scenario_id)
          .join(Pr, Pr.id == ScenarioRecommendation.priority_id)
          .where(ScenarioRecommendation.archived_at.is_(None), Scenario.archived_at.is_(None),
                 access.visibility_filter(cu)))
    if q:
        for term in normalize(q).split()[:8]:
            qy = qy.where(or_(Scenario.search_text.like(f"%{term}%"),
                              func.lower(Scenario.reference_no).like(f"%{term}%")))
    if recommendation:
        qy = qy.where(ScenarioRecommendation.recommendation == recommendation)
    if priority_id:
        qy = qy.where(ScenarioRecommendation.priority_id == priority_id)
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    rows = db.execute(qy.order_by(Pr.sort_order, Scenario.reference_no).offset((page - 1) * page_size)
                      .limit(page_size)).all()
    names = _names(db, [r.created_by for r, *_ in rows])
    items = []
    for r, s, pr in rows:
        d = rec_out(db, r, {r.priority_id: pr}, names)
        d.update(scenario_id=str(s.id), reference_no=s.reference_no, scenario_name=s.name_ar)
        items.append(d)
    dist = db.execute(select(ScenarioRecommendation.recommendation, func.count())
                      .join(Scenario, Scenario.id == ScenarioRecommendation.scenario_id)
                      .where(ScenarioRecommendation.archived_at.is_(None), Scenario.archived_at.is_(None),
                             access.visibility_filter(cu))
                      .group_by(ScenarioRecommendation.recommendation)).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size,
            "distribution": {k: n for k, n in dist}}
