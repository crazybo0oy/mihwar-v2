"""Current-state evaluation (tab 8): versioned criteria and weights, scoring, weighted result, coverage.

Result rules (documented in docs/EVALUATION_METHOD.md):
- Each criterion is rated 1–5, "not evaluated" or "not applicable".
- Weighted result = sum(weight × score) / sum(weight) over rated criteria only (scale 1–5), shown also as %.
- Coverage = weight of rated criteria / weight of applicable criteria (not-applicable excluded) × 100.
  Not-evaluated criteria are never counted as met: they lower coverage and the result is flagged partial.
- An evaluation uses the criteria set that was current when it was started. Changing criteria creates a
  new set and never alters existing evaluations. Approved evaluations are read-only, with result frozen.
"""
import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.services.counters import lock_counter
from app.models.base import utcnow
from app.models.evaluation import (
    EvaluationCriteriaSet, EvaluationCriterion, EvaluationCriterionVersion, EvaluationScore, ScenarioEvaluation,
)
from app.models.identity import User
from app.models.scenario import ReferenceCounter, Scenario
from app.security.deps import CurrentUser
from app.services import access, audit
from app.services.notifications import notify

LEVELS = {1: "ضعيف جدا", 2: "ضعيف", 3: "مقبول", 4: "جيد", 5: "ممتاز"}
STATE_AR = {"scored": "مقيم", "not_evaluated": "لم يتم التقييم", "not_applicable": "لا ينطبق"}
REVIEW_SOON_DAYS = 14
DEFAULT_REVIEW_MONTHS = 12

DEFAULT_CRITERIA = [
    ("data_quality", "جودة البيانات والتوثيق",
     "اكتمال بطاقة السيناريو ودقتها، وتوفر الوثائق الأساسية (وثيقة المشروع، التصميم، الأدلة) وحداثتها."),
    ("instructional_design", "جودة التصميم التعليمي",
     "وضوح الاحتياج التدريبي والأهداف القابلة للقياس، واتساق المحتوى مع الأهداف، ووجود تحليل احتياجات موثق."),
    ("interaction_design", "جودة التصميم التفاعلي",
     "مستوى التفاعلية ونقاط القرار والمسارات المتعددة والتغذية الراجعة وسهولة الاستخدام."),
    ("technical_readiness", "الجاهزية الفنية",
     "استقرار التشغيل، ومطابقة الأجهزة والمواصفات، وحالة التراخيص والدعم الفني، والمشكلات الفنية القائمة."),
    ("operational_readiness", "الجاهزية التشغيلية",
     "توفر الأجهزة والمدربين وجدول التشغيل ودليل التشغيل، وإمكانية التشغيل وفق الحاجة."),
    ("usage_level", "مستوى الاستخدام",
     "عدد الجلسات والمتدربين وساعات التدريب مقارنة بالفئة المستهدفة، وتاريخ آخر استخدام."),
    ("maintainability", "قابلية الصيانة والتطوير",
     "إمكانية التعديل الداخلي، والاعتماد على أطراف خارجية، وتوفر الوثائق الفنية ودليل الصيانة والمستودع."),
    ("source_files", "توفر الملفات المصدرية",
     "توفر الملفات المصدرية في موقع حفظ معتمد، مع نسخ احتياطية ومستودع للشفرة."),
    ("assessment_tools", "فاعلية أدوات التقييم",
     "وجود آلية تقييم للمتدربين واختبارات قبلية وبعدية ومعايير نجاح واضحة، ومدى صلاحيتها للقياس."),
    ("results_data", "توفر بيانات النتائج والأثر",
     "توفر نتائج مقاسة وأدلة على انتقال أثر التدريب ومصادر بيانات موثقة."),
]


def _today() -> date:
    from app.services.workflow import today_local
    return today_local()


def _add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    return d


def default_review_date() -> date:
    return _add_months(_today(), DEFAULT_REVIEW_MONTHS)


# ------------------------------------------------------------------ criteria sets
def current_set_no(db: Session) -> int | None:
    return db.scalar(select(func.max(EvaluationCriteriaSet.set_no)))


def sync_criteria(db: Session) -> None:
    """Create the ten default criteria (equal weights) as set 1 on a fresh database. Never overwrites."""
    if current_set_no(db) is not None:
        return
    db.add(EvaluationCriteriaSet(set_no=1, note="المعايير الافتراضية (أوزان متساوية)"))
    db.flush()
    for i, (code, name, desc) in enumerate(DEFAULT_CRITERIA):
        c = EvaluationCriterion(code=code, is_system=True)
        db.add(c)
        db.flush()
        db.add(EvaluationCriterionVersion(criterion_id=c.id, set_no=1, name_ar=name, description=desc,
                                          weight=100 // len(DEFAULT_CRITERIA), sort_order=(i + 1) * 10))
    db.flush()


def criteria_of_set(db: Session, set_no: int) -> list[dict]:
    rows = db.execute(select(EvaluationCriterionVersion, EvaluationCriterion.code)
                      .join(EvaluationCriterion, EvaluationCriterion.id == EvaluationCriterionVersion.criterion_id)
                      .where(EvaluationCriterionVersion.set_no == set_no)
                      .order_by(EvaluationCriterionVersion.sort_order, EvaluationCriterionVersion.name_ar)).all()
    return [{"version_id": str(v.id), "criterion_id": str(v.criterion_id), "code": code, "name_ar": v.name_ar,
             "description": v.description, "weight": v.weight, "sort_order": v.sort_order} for v, code in rows]


def _set_meta(db: Session, cs: EvaluationCriteriaSet) -> dict:
    u = db.get(User, cs.created_by) if cs.created_by else None
    used = db.scalar(select(func.count()).select_from(ScenarioEvaluation)
                     .where(ScenarioEvaluation.set_no == cs.set_no, ScenarioEvaluation.archived_at.is_(None))) or 0
    return {"set_no": cs.set_no, "note": cs.note, "created_at": cs.created_at.isoformat(),
            "created_by_name": u.full_name if u else "النظام", "evaluations": used}


def criteria_overview(db: Session) -> dict:
    n = current_set_no(db)
    sets = list(db.scalars(select(EvaluationCriteriaSet).order_by(EvaluationCriteriaSet.set_no.desc())))
    return {"current_set_no": n, "criteria": criteria_of_set(db, n) if n else [],
            "sets": [_set_meta(db, cs) for cs in sets]}


def save_criteria(db: Session, data, cu: CurrentUser, ip: str | None) -> dict:
    """Create a new criteria set from the submitted list. Earlier sets and evaluations stay unchanged."""
    cur = current_set_no(db)
    db.execute(select(EvaluationCriteriaSet).where(EvaluationCriteriaSet.set_no == cur).with_for_update())
    if data.expected_set_no != cur:
        raise Conflict("عدّل مستخدم آخر المعايير بعد فتحك للصفحة. حدّث الصفحة وأعد المحاولة.", code="version_conflict")
    items = data.criteria
    names = [i.name_ar.strip() for i in items]
    if len(set(names)) != len(names):
        raise AppError("يوجد معياران بالاسم نفسه.", code="validation_error", status_code=422)
    total = sum(i.weight for i in items)
    if total != 100:
        raise AppError(f"مجموع الأوزان يجب أن يساوي 100 (المجموع الحالي {total}).", code="validation_error",
                       status_code=422)
    before = criteria_of_set(db, cur) if cur else []
    known = {c["criterion_id"]: c for c in before}
    for i in items:
        if i.criterion_id and str(i.criterion_id) not in known:
            raise AppError("معيار غير موجود في الإصدار الحالي.", code="validation_error", status_code=422)
    after_sig = [(str(i.criterion_id) if i.criterion_id else None, i.name_ar.strip(), (i.description or "").strip(),
                  i.weight) for i in items]
    before_sig = [(c["criterion_id"], c["name_ar"], (c["description"] or "").strip(), c["weight"]) for c in before]
    if after_sig == before_sig:
        raise AppError("لا توجد تغييرات على المعايير أو الأوزان.", code="no_changes", status_code=422)
    new_no = (cur or 0) + 1
    db.add(EvaluationCriteriaSet(set_no=new_no, note=data.note, created_by=cu.id))
    db.flush()
    kept = set()
    for idx, i in enumerate(items):
        if i.criterion_id:
            crit = db.get(EvaluationCriterion, i.criterion_id)
        else:
            crit = EvaluationCriterion(code=f"c_{uuid.uuid4().hex[:12]}", created_by=cu.id, updated_by=cu.id)
            db.add(crit)
            db.flush()
        crit.is_active = True
        kept.add(crit.id)
        db.add(EvaluationCriterionVersion(criterion_id=crit.id, set_no=new_no, name_ar=i.name_ar.strip(),
                                          description=i.description, weight=i.weight, sort_order=(idx + 1) * 10))
    for c in before:
        if uuid.UUID(c["criterion_id"]) not in kept:
            crit = db.get(EvaluationCriterion, uuid.UUID(c["criterion_id"]))
            crit.is_active = False
            crit.updated_by = cu.id
    db.flush()
    audit.record(db, "update", user=cu.user, entity_type="evaluation_criteria", entity_id=new_no,
                 entity_label=f"معايير التقييم – الإصدار {new_no}", ip=ip, note=data.note,
                 changes={"criteria": {"from": [f"{c['name_ar']} ({c['weight']})" for c in before],
                                       "to": [f"{n} ({w})" for _, n, _, w in after_sig]}})
    db.commit()
    return criteria_overview(db)


# ------------------------------------------------------------------ scoring
def compute(rows: list[tuple[str, int | None, int]]) -> dict:
    """rows: (state, score, weight). Returns the weighted result and coverage (None when undefined)."""
    rated = [(s, w) for st, s, w in rows if st == "scored"]
    applicable_w = sum(w for st, _, w in rows if st != "not_applicable")
    rated_w = sum(w for _, w in rated)
    out = {"rated": len(rated), "not_evaluated": sum(1 for st, *_ in rows if st == "not_evaluated"),
           "not_applicable": sum(1 for st, *_ in rows if st == "not_applicable"), "total": len(rows),
           "result_score": None, "result_pct": None, "level": None, "coverage_pct": None, "partial": False}
    if applicable_w:
        out["coverage_pct"] = int((Decimal(rated_w) * 100 / applicable_w).to_integral_value(ROUND_HALF_UP))
    if rated_w:
        avg = (Decimal(sum(s * w for s, w in rated)) / rated_w).quantize(Decimal("0.01"), ROUND_HALF_UP)
        out["result_score"] = float(avg)
        out["result_pct"] = int((avg * 20).to_integral_value(ROUND_HALF_UP))
        out["level"] = LEVELS[max(1, min(5, int(avg.to_integral_value(ROUND_HALF_UP))))]
        out["partial"] = out["coverage_pct"] is not None and out["coverage_pct"] < 100
    return out


def _score_rows(db: Session, ev: ScenarioEvaluation):
    return db.execute(select(EvaluationScore, EvaluationCriterionVersion)
                      .join(EvaluationCriterionVersion,
                            EvaluationCriterionVersion.id == EvaluationScore.criterion_version_id)
                      .where(EvaluationScore.evaluation_id == ev.id)
                      .order_by(EvaluationCriterionVersion.sort_order)).all()


def evaluation_out(db: Session, ev: ScenarioEvaluation, with_scores: bool = True) -> dict:
    rows = _score_rows(db, ev)
    res = compute([(sc.state, sc.score, v.weight) for sc, v in rows])
    if ev.status == "approved":  # frozen at approval
        res.update(result_score=float(ev.result_score) if ev.result_score is not None else None,
                   result_pct=ev.result_pct, coverage_pct=ev.coverage_pct)
    ids = {ev.created_by, ev.approved_by, ev.updated_by} | {sc.evaluated_by for sc, _ in rows}
    names = {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({i for i in ids if i})))}
    today = _today()
    out = {
        "id": str(ev.id), "evaluation_no": ev.evaluation_no, "status": ev.status, "set_no": ev.set_no,
        "summary": ev.summary, "version": ev.version, "is_current": ev.is_current, "is_demo": ev.is_demo,
        "created_at": ev.created_at.isoformat(), "created_by_name": names.get(ev.created_by),
        "updated_at": ev.updated_at.isoformat(), "approved_at": ev.approved_at.isoformat() if ev.approved_at else None,
        "approved_by_name": names.get(ev.approved_by),
        "next_review_date": ev.next_review_date.isoformat() if ev.next_review_date else None,
        "review_state": review_state(ev, today), **res,
    }
    if with_scores:
        out["scores"] = [{
            "id": str(sc.id), "criterion_id": str(v.criterion_id), "name_ar": v.name_ar, "description": v.description,
            "weight": v.weight, "state": sc.state, "score": sc.score, "level": LEVELS.get(sc.score),
            "justification": sc.justification, "evidence": sc.evidence,
            "evaluated_by_name": names.get(sc.evaluated_by),
            "evaluated_at": sc.evaluated_at.isoformat() if sc.evaluated_at else None,
        } for sc, v in rows]
    return out


def review_state(ev: ScenarioEvaluation, today: date) -> str | None:
    if ev.status != "approved" or not ev.is_current or not ev.next_review_date:
        return None
    if ev.next_review_date < today:
        return "overdue"
    if ev.next_review_date <= today + timedelta(days=REVIEW_SOON_DAYS):
        return "due_soon"
    return "scheduled"


# ------------------------------------------------------------------ evaluations
def next_evaluation_no(db: Session, demo: bool = False) -> str:
    year = _today().year
    key = f"{'demo_' if demo else ''}evaluation:{year}"
    c = lock_counter(db, key)
    c.last_value += 1
    db.flush()
    return f"{'DEMO-' if demo else ''}EVL-{year}-{c.last_value:04d}"


def can_manage(cu: CurrentUser, s: Scenario) -> bool:
    return cu.has("evaluations.manage") and access.can_view(cu, s) and s.archived_at is None


def can_approve(cu: CurrentUser, s: Scenario) -> bool:
    return can_manage(cu, s) and cu.has("workflow.approve")


def _ensure_manage(cu: CurrentUser, s: Scenario) -> None:
    access.ensure_view(cu, s)
    if s.archived_at is not None:
        raise Forbidden("لا يمكن تقييم سيناريو مؤرشف. استعده أولا.")
    if not cu.has("evaluations.manage"):
        raise Forbidden("ليست لديك صلاحية تقييم الوضع الراهن.")


def _draft_of(db: Session, scenario_id) -> ScenarioEvaluation | None:
    return db.scalar(select(ScenarioEvaluation).where(
        ScenarioEvaluation.scenario_id == scenario_id, ScenarioEvaluation.status == "draft",
        ScenarioEvaluation.archived_at.is_(None)))


def _latest_approved(db: Session, scenario_id) -> ScenarioEvaluation | None:
    return db.scalar(select(ScenarioEvaluation).where(
        ScenarioEvaluation.scenario_id == scenario_id, ScenarioEvaluation.status == "approved",
        ScenarioEvaluation.archived_at.is_(None)).order_by(ScenarioEvaluation.approved_at.desc()).limit(1))


def scenario_evaluations(db: Session, s: Scenario, cu: CurrentUser) -> dict:
    draft = _draft_of(db, s.id)
    approved = list(db.scalars(select(ScenarioEvaluation).where(
        ScenarioEvaluation.scenario_id == s.id, ScenarioEvaluation.status == "approved",
        ScenarioEvaluation.archived_at.is_(None)).order_by(ScenarioEvaluation.approved_at.desc())))
    cur = current_set_no(db)
    return {
        "draft": evaluation_out(db, draft) if draft else None,
        "latest": evaluation_out(db, approved[0]) if approved else None,
        "history": [evaluation_out(db, e, with_scores=False) for e in approved],
        "current_set_no": cur, "draft_outdated": bool(draft and draft.set_no != cur),
        "can_manage": can_manage(cu, s), "can_approve": can_approve(cu, s),
        "levels": LEVELS, "default_review_date": default_review_date().isoformat(),
    }


def create_evaluation(db: Session, s: Scenario, from_previous: bool, cu: CurrentUser, ip: str | None,
                      *, demo: bool = False) -> ScenarioEvaluation:
    _ensure_manage(cu, s)
    db.execute(select(Scenario.id).where(Scenario.id == s.id).with_for_update())
    if _draft_of(db, s.id):
        raise Conflict("توجد مسودة تقييم مفتوحة لهذا السيناريو. أكملها أو ألغها أولا.", code="draft_exists")
    set_no = current_set_no(db)
    ev = ScenarioEvaluation(evaluation_no=next_evaluation_no(db, demo), scenario_id=s.id, set_no=set_no,
                            status="draft", created_by=cu.id, updated_by=cu.id, is_demo=demo)
    db.add(ev)
    db.flush()
    prev = {}
    latest = _latest_approved(db, s.id) if from_previous else None
    if latest:
        for sc, v in _score_rows(db, latest):
            prev[v.criterion_id] = sc
    for c in criteria_of_set(db, set_no):
        p = prev.get(uuid.UUID(c["criterion_id"]))
        db.add(EvaluationScore(
            evaluation_id=ev.id, criterion_version_id=uuid.UUID(c["version_id"]),
            state=p.state if p else "not_evaluated", score=p.score if p else None,
            justification=p.justification if p else None, evidence=p.evidence if p else None,
            evaluated_by=p.evaluated_by if p else None, evaluated_at=p.evaluated_at if p else None))
    db.flush()
    audit.record(db, "create", user=cu.user, entity_type="evaluation", entity_id=ev.id,
                 entity_label=f"{ev.evaluation_no} – {s.name_ar}", ip=ip,
                 note=f"إصدار المعايير {set_no}" + (f"، منسوخ من {latest.evaluation_no}" if latest else ""))
    db.commit()
    return ev


def get_evaluation(db: Session, cu: CurrentUser, evaluation_id) -> tuple[ScenarioEvaluation, Scenario]:
    ev = db.get(ScenarioEvaluation, evaluation_id)
    if ev is None or ev.archived_at is not None:
        raise NotFound("التقييم غير موجود.")
    s = db.get(Scenario, ev.scenario_id)
    access.ensure_view(cu, s)
    return ev, s


def _ensure_draft(ev: ScenarioEvaluation, version: int) -> None:
    if ev.status != "draft":
        raise Conflict("التقييم معتمد ولا يمكن تعديله. ابدأ تقييما جديدا.", code="evaluation_approved")
    if ev.version != version:
        raise Conflict("عدّل مستخدم آخر هذا التقييم. حدّث الصفحة وأعد المحاولة.", code="version_conflict")


def update_evaluation(db: Session, ev: ScenarioEvaluation, s: Scenario, data, cu: CurrentUser, ip: str | None):
    _ensure_manage(cu, s)
    _ensure_draft(ev, data.version)
    scores = {sc.id: sc for sc, _ in _score_rows(db, ev)}
    now = utcnow()
    changed = 0
    for item in data.scores:
        sc = scores.get(item.id)
        if sc is None:
            raise AppError("معيار لا ينتمي إلى هذا التقييم.", code="validation_error", status_code=422)
        new = (item.state, item.score if item.state == "scored" else None, item.justification, item.evidence)
        if new != (sc.state, sc.score, sc.justification, sc.evidence):
            sc.state, sc.score, sc.justification, sc.evidence = new
            sc.evaluated_by, sc.evaluated_at = cu.id, now
            changed += 1
    summary_changed = (data.summary or None) != ev.summary
    ev.summary = data.summary or None
    ev.updated_by = cu.id
    ev.updated_at = now
    db.flush()
    if changed or summary_changed:
        audit.record(db, "update", user=cu.user, entity_type="evaluation", entity_id=ev.id,
                     entity_label=f"{ev.evaluation_no} – {s.name_ar}", ip=ip, note=f"معايير معدلة: {changed}")
    db.commit()
    return ev


def approve_evaluation(db: Session, ev: ScenarioEvaluation, s: Scenario, data, cu: CurrentUser, ip: str | None):
    _ensure_manage(cu, s)
    if not cu.has("workflow.approve"):
        raise Forbidden("اعتماد التقييم يتطلب صلاحية الاعتماد.")
    _ensure_draft(ev, data.version)
    rows = _score_rows(db, ev)
    res = compute([(sc.state, sc.score, v.weight) for sc, v in rows])
    if not res["rated"]:
        raise AppError("لا يمكن اعتماد تقييم دون تقييم معيار واحد على الأقل.", code="validation_error",
                       status_code=422)
    missing = [v.name_ar for sc, v in rows if sc.state == "scored" and not (sc.justification or "").strip()]
    if missing:
        raise AppError("اكتب مبررات التقييم للمعايير: " + "، ".join(missing), code="validation_error",
                       status_code=422)
    review = data.next_review_date or default_review_date()
    if review <= _today():
        raise AppError("موعد المراجعة القادمة يجب أن يكون بعد اليوم.", code="validation_error", status_code=422)
    db.execute(update(ScenarioEvaluation).where(ScenarioEvaluation.scenario_id == s.id,
                                                ScenarioEvaluation.id != ev.id)
               .values(is_current=False).execution_options(synchronize_session="fetch"))
    ev.status, ev.is_current = "approved", True
    ev.result_score = Decimal(str(res["result_score"]))
    ev.result_pct, ev.coverage_pct = res["result_pct"], res["coverage_pct"]
    ev.approved_by, ev.approved_at = cu.id, utcnow()
    ev.next_review_date = review
    ev.summary = data.summary if data.summary is not None else ev.summary
    ev.updated_by = cu.id
    db.flush()
    audit.record(db, "approve", user=cu.user, entity_type="evaluation", entity_id=ev.id,
                 entity_label=f"{ev.evaluation_no} – {s.name_ar}", ip=ip,
                 changes={"result_score": {"from": None, "to": res["result_score"]},
                          "coverage_pct": {"from": None, "to": res["coverage_pct"]},
                          "next_review_date": {"from": None, "to": review.isoformat()}})
    if ev.created_by and ev.created_by != cu.id:
        notify(db, ev.created_by, "evaluation_approved", "اعتمد تقييم الوضع الراهن: " + s.name_ar[:150],
               f"{ev.evaluation_no} – النتيجة {res['result_score']} من 5 ({res['level']})، التغطية {res['coverage_pct']}٪.",
               link=f"#/scenario?id={s.id}&tab=evaluation", entity_type="evaluation", entity_id=ev.id)
    db.commit()
    return ev


def discard_draft(db: Session, ev: ScenarioEvaluation, s: Scenario, version: int, cu: CurrentUser, ip: str | None):
    _ensure_manage(cu, s)
    _ensure_draft(ev, version)
    ev.archived_at, ev.archived_by, ev.updated_by = utcnow(), cu.id, cu.id
    db.flush()
    audit.record(db, "archive", user=cu.user, entity_type="evaluation", entity_id=ev.id,
                 entity_label=f"{ev.evaluation_no} – {s.name_ar}", ip=ip, note="إلغاء مسودة تقييم")
    db.commit()


# ------------------------------------------------------------------ module list
def list_evaluations(db: Session, cu: CurrentUser, *, q=None, state=None, review=None, level=None,
                     sort="reference_no", page=1, page_size=20) -> dict:
    from app.services.scenarios import normalize
    Latest = select(ScenarioEvaluation).where(ScenarioEvaluation.is_current.is_(True),
                                              ScenarioEvaluation.archived_at.is_(None)).subquery()
    Draft = select(ScenarioEvaluation.scenario_id, ScenarioEvaluation.evaluation_no, ScenarioEvaluation.updated_at) \
        .where(ScenarioEvaluation.status == "draft", ScenarioEvaluation.archived_at.is_(None)).subquery()
    # Columns are read back by label: reading them by Column object fails intermittently once the
    # compiled statement is served from SQLAlchemy's cache (a new subquery object each call).
    ev_cols = [Latest.c[c].label(f"ev_{c}") for c in
               ("id", "evaluation_no", "result_score", "result_pct", "coverage_pct", "approved_at", "next_review_date")]
    qy = (select(Scenario, *ev_cols, Draft.c.evaluation_no.label("draft_no"), Draft.c.updated_at.label("draft_at"))
          .outerjoin(Latest, Latest.c.scenario_id == Scenario.id)
          .outerjoin(Draft, Draft.c.scenario_id == Scenario.id)
          .where(access.visibility_filter(cu), Scenario.archived_at.is_(None)))
    if q:
        for term in normalize(q).split()[:8]:
            qy = qy.where(or_(Scenario.search_text.like(f"%{term}%"),
                              func.lower(Scenario.reference_no).like(f"%{term}%")))
    if state == "none":
        qy = qy.where(Latest.c.id.is_(None), Draft.c.evaluation_no.is_(None))
    elif state == "draft":
        qy = qy.where(Draft.c.evaluation_no.is_not(None))
    elif state == "approved":
        qy = qy.where(Latest.c.id.is_not(None))
    today = _today()
    if review == "overdue":
        qy = qy.where(Latest.c.next_review_date < today)
    elif review == "due_soon":
        qy = qy.where(Latest.c.next_review_date >= today,
                      Latest.c.next_review_date <= today + timedelta(days=REVIEW_SOON_DAYS))
    if level:
        lo = Decimal(level) - Decimal("0.5")
        qy = qy.where(Latest.c.result_score >= lo, Latest.c.result_score < lo + 1)
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    sorts = {"reference_no": Scenario.reference_no, "name": Scenario.name_ar, "score": Latest.c.result_score,
             "review": Latest.c.next_review_date, "approved": Latest.c.approved_at}
    col = sorts.get(sort.lstrip("-"), Scenario.reference_no)
    order = col.desc().nulls_last() if sort.startswith("-") else col.asc().nulls_last()
    rows = db.execute(qy.order_by(order, Scenario.reference_no).offset((page - 1) * page_size).limit(page_size)).all()
    items = []
    for r in rows:
        s = r[0]
        m = r._mapping
        score = m["ev_result_score"]
        rs = None
        nrd = m["ev_next_review_date"]
        if m["ev_id"] is not None and nrd:
            rs = "overdue" if nrd < today else "due_soon" if nrd <= today + timedelta(days=REVIEW_SOON_DAYS) \
                else "scheduled"
        items.append({
            "scenario_id": str(s.id), "reference_no": s.reference_no, "name_ar": s.name_ar, "is_demo": s.is_demo,
            "evaluation_no": m["ev_evaluation_no"], "result_score": float(score) if score is not None else None,
            "result_pct": m["ev_result_pct"], "coverage_pct": m["ev_coverage_pct"],
            "level": LEVELS[max(1, min(5, int(Decimal(score).to_integral_value(ROUND_HALF_UP))))] if score else None,
            "approved_at": m["ev_approved_at"].isoformat() if m["ev_approved_at"] else None,
            "next_review_date": nrd.isoformat() if nrd else None, "review_state": rs,
            "draft_no": m["draft_no"], "draft_at": m["draft_at"].isoformat() if m["draft_at"] else None,
        })
    base = select(Scenario.id).where(access.visibility_filter(cu), Scenario.archived_at.is_(None)).subquery()
    n_all = db.scalar(select(func.count()).select_from(base)) or 0
    n_eval = db.scalar(select(func.count(func.distinct(ScenarioEvaluation.scenario_id))).where(
        ScenarioEvaluation.is_current.is_(True), ScenarioEvaluation.archived_at.is_(None),
        ScenarioEvaluation.scenario_id.in_(select(base.c.id)))) or 0
    return {"items": items, "total": total, "page": page, "page_size": page_size,
            "summary": {"scenarios": n_all, "evaluated": n_eval}}


# ------------------------------------------------------------------ review-date reminders
def run_review_notifications(db: Session) -> dict:
    """Remind evaluation managers once when a scenario review is within 14 days, and once when overdue."""
    from app.services.workflow import users_with
    today = today_ = _today()
    base = select(ScenarioEvaluation).join(Scenario, Scenario.id == ScenarioEvaluation.scenario_id).where(
        ScenarioEvaluation.is_current.is_(True), ScenarioEvaluation.archived_at.is_(None),
        ScenarioEvaluation.next_review_date.is_not(None), Scenario.archived_at.is_(None))
    soon = list(db.scalars(base.where(ScenarioEvaluation.review_soon_sent_at.is_(None),
                                      ScenarioEvaluation.next_review_date >= today_,
                                      ScenarioEvaluation.next_review_date <= today + timedelta(days=REVIEW_SOON_DAYS))))
    late = list(db.scalars(base.where(ScenarioEvaluation.review_over_sent_at.is_(None),
                                      ScenarioEvaluation.next_review_date < today_)))
    if not soon and not late:
        return {"review_due_soon": 0, "review_overdue": 0}
    managers = users_with(db, "evaluations.manage")
    now = utcnow()
    for ev, kind in [(e, "soon") for e in soon] + [(e, "late") for e in late]:
        s = db.get(Scenario, ev.scenario_id)
        for u in managers:
            if kind == "soon":
                notify(db, u.id, "evaluation_review_due", "اقترب موعد مراجعة سيناريو: " + s.name_ar[:150],
                       f"موعد مراجعة تقييم الوضع الراهن {ev.next_review_date.isoformat()} ({ev.evaluation_no}).",
                       link=f"#/scenario?id={s.id}&tab=evaluation", entity_type="evaluation", entity_id=ev.id)
            else:
                notify(db, u.id, "evaluation_review_overdue", "تجاوز موعد مراجعة سيناريو: " + s.name_ar[:150],
                       f"كان موعد المراجعة {ev.next_review_date.isoformat()} ({ev.evaluation_no}).",
                       link=f"#/scenario?id={s.id}&tab=evaluation", entity_type="evaluation", entity_id=ev.id)
        col = "review_soon_sent_at" if kind == "soon" else "review_over_sent_at"
        db.execute(update(ScenarioEvaluation).where(ScenarioEvaluation.id == ev.id).values({col: now})
                   .execution_options(synchronize_session=False))
    return {"review_due_soon": len(soon), "review_overdue": len(late)}
