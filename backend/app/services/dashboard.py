"""Executive dashboard (section 6): 12 cards and 10 charts computed live from the analytics dataset."""
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.workflow import Assignment
from app.security.deps import CurrentUser
from app.services import analytics
from app.services.analytics import UNSET, distribution, pct

# key, default title, icon
CARDS = [
    ("total", "إجمالي السيناريوهات المسجلة", "library"),
    ("active", "السيناريوهات الفعالة", "circle-check"),
    ("inactive", "السيناريوهات غير الفعالة", "circle-off"),
    ("in_development", "السيناريوهات قيد التطوير", "hammer"),
    ("needs_update", "تحتاج إلى تحديث", "refresh-cw"),
    ("complete", "مكتملة البيانات", "file-check-2"),
    ("incomplete", "غير مكتملة البيانات", "file-warning"),
    ("approved", "السيناريوهات المعتمدة", "badge-check"),
    ("pending_review", "بانتظار المراجعة", "hourglass"),
    ("source_files", "تتوفر ملفاتها المصدرية", "folder-git-2"),
    ("course_linked", "مرتبطة بدورات تدريبية", "graduation-cap"),
    ("inventory_pct", "نسبة إنجاز عملية الحصر", "gauge"),
]
# key, default title, default type, allowed types
CHARTS = [
    ("by_category", "توزيع السيناريوهات حسب التصنيف", "bar", ("bar", "doughnut", "pie", "line")),
    ("by_status", "توزيع السيناريوهات حسب الحالة التشغيلية", "doughnut", ("bar", "doughnut", "pie")),
    ("by_beneficiary", "توزيع السيناريوهات حسب الجهة المستفيدة", "bar", ("bar", "doughnut", "pie")),
    ("by_technology", "توزيع السيناريوهات حسب تقنية التطوير", "bar", ("bar", "doughnut", "pie")),
    ("by_year", "توزيع السيناريوهات حسب سنة التطوير", "line", ("bar", "line")),
    ("by_priority", "توزيع السيناريوهات حسب أولوية التحسين", "bar", ("bar", "doughnut", "pie")),
    ("staff_progress", "متابعة إنجاز الموظفين", "bar", ("bar",)),
    ("completeness", "نسبة اكتمال البيانات", "bar", ("bar", "doughnut")),
    ("objectives_linked", "نسبة السيناريوهات المرتبطة بأهداف تدريبية", "doughnut", ("doughnut", "pie", "bar")),
    ("assessment_tools", "نسبة السيناريوهات التي تتوفر لها أدوات تقييم", "doughnut", ("doughnut", "pie", "bar")),
]
BUCKETS = ["0–24٪", "25–49٪", "50–74٪", "75–99٪", "100٪"]


def _bucket(p):
    if p is None:
        return UNSET
    return BUCKETS[4] if p >= 100 else BUCKETS[min(3, p // 25)]


def compute(db: Session, cu: CurrentUser, filters: dict) -> dict:
    rows = analytics.dataset(db, cu, filters)
    n = len(rows)
    sc = Counter(r["status_code"] for r in rows)
    complete = sum(1 for r in rows if r.get("completeness") == 100)
    approved = sum(1 for r in rows if r["data_status"] == "approved")
    cards = {
        "total": {"value": n},
        "active": {"value": sum(sc[c] for c in analytics.ACTIVE)},
        "inactive": {"value": sum(sc[c] for c in analytics.INACTIVE)},
        "in_development": {"value": sum(sc[c] for c in analytics.IN_DEV)},
        "needs_update": {"value": sc["needs_update"]},
        "complete": {"value": complete},
        "incomplete": {"value": n - complete},
        "approved": {"value": approved},
        "pending_review": {"value": sum(1 for r in rows if r["data_status"] == "pending_review")},
        "source_files": {"value": sum(1 for r in rows if r["has_source_files"] is True),
                         "hint": f"لم تحدد لـ {sum(1 for r in rows if r['has_source_files'] is None)}"},
        "course_linked": {"value": sum(1 for r in rows if r["courses"])},
        "inventory_pct": {"value": pct(approved, n), "unit": "%", "hint": f"{approved} معتمد من {n}"},
    }
    for k, c in cards.items():
        if k not in ("total", "inventory_pct") and n:
            c.setdefault("hint", f"{pct(c['value'], n)}٪ من الإجمالي")
    prio_order = [r["dev_priority"] for r in sorted((r for r in rows if r["dev_priority"]),
                                                     key=lambda r: r["dev_priority_rank"] or 0)]
    years = sorted({r["dev_year"] for r in rows})
    charts = {
        "by_category": distribution(rows, "category"),
        "by_status": distribution(rows, "status"),
        "by_beneficiary": distribution(rows, "beneficiary"),
        "by_technology": distribution(rows, "technology"),
        "by_year": [{"label": str(y), "value": sum(1 for r in rows if r["dev_year"] == y)} for y in years],
        "by_priority": distribution(rows, "dev_priority", list(dict.fromkeys(prio_order))),
        "staff_progress": staff_progress(db, rows, filters.get("assignee_id")),
        "completeness": distribution([{**r, "b": _bucket(r.get("completeness"))} for r in rows], "b", BUCKETS),
        "objectives_linked": _yes_no(rows, lambda r: bool(r["objectives"]) or r["has_measurable_objectives"] is True,
                                     "مرتبطة بأهداف", "غير مرتبطة"),
        "assessment_tools": _yes_no(rows, lambda r: r["has_assessment"], "تتوفر أداة تقييم", "لا تتوفر", tri=True),
    }
    avg_c = [r["completeness"] for r in rows if r.get("completeness") is not None]
    return {"cards": cards, "charts": charts, "count": n,
            "avg_completeness": round(sum(avg_c) / len(avg_c)) if avg_c else None}


def _yes_no(rows, pred, yes, no, tri=False):
    if tri:
        vals = [pred(r) for r in rows]
        out = [{"label": yes, "value": sum(1 for v in vals if v is True)},
               {"label": no, "value": sum(1 for v in vals if v is False)},
               {"label": "لم يحدد", "value": sum(1 for v in vals if v is None)}]
    else:
        y = sum(1 for r in rows if pred(r))
        out = [{"label": yes, "value": y}, {"label": no, "value": len(rows) - y}]
    return [x for x in out if x["value"]]


def staff_progress(db: Session, rows: list[dict], assignee_id=None) -> list[dict]:
    ids = {r["id"] for r in rows}
    agg: dict = {}
    from app.models.identity import User
    names = {u.id: u.full_name for u in db.scalars(select(User))}
    for a in db.scalars(select(Assignment).where(Assignment.archived_at.is_(None), Assignment.status != "cancelled")):
        if str(a.scenario_id) not in ids or (assignee_id and str(a.assignee_id) != str(assignee_id)):
            continue
        d = agg.setdefault(a.assignee_id, {"label": names.get(a.assignee_id, "—"), "completed": 0, "open": 0})
        d["completed" if a.status == "completed" else "open"] += 1
    out = sorted(agg.values(), key=lambda d: -(d["completed"] + d["open"]))
    for d in out:
        d["value"] = d["completed"]
        d["pct"] = pct(d["completed"], d["completed"] + d["open"])
    return out


# ---------------------------------------------------------------- 2.1.0: drill-down from a dashboard figure
CARD_TEST = {
    "total": lambda r: True,
    "active": lambda r: r["status_code"] in analytics.ACTIVE,
    "inactive": lambda r: r["status_code"] in analytics.INACTIVE,
    "in_development": lambda r: r["status_code"] in analytics.IN_DEV,
    "needs_update": lambda r: r["status_code"] == "needs_update",
    "complete": lambda r: r.get("completeness") == 100,
    "incomplete": lambda r: r.get("completeness") != 100,
    "approved": lambda r: r["data_status"] == "approved",
    "inventory_pct": lambda r: r["data_status"] == "approved",
    "pending_review": lambda r: r["data_status"] == "pending_review",
    "source_files": lambda r: r["has_source_files"] is True,
    "course_linked": lambda r: bool(r["courses"]),
}
CHART_FIELD = {"by_category": "category", "by_status": "status", "by_beneficiary": "beneficiary",
               "by_technology": "technology", "by_priority": "dev_priority"}


def _label_of(r, field):
    v = r.get(field)
    return str(v) if v not in (None, "") else UNSET


def drill_ids(db: Session, cu: CurrentUser, filters: dict, kind: str, key: str, label: str | None) -> tuple[set, str]:
    """The scenario ids behind one dashboard card or one chart slice, and a title for the register banner.
    Uses the same dataset and the same tests as compute(), so the register shows exactly the counted rows."""
    rows = analytics.dataset(db, cu, filters)
    title = dict((k, t) for k, t, _ in CARDS).get(key) if kind == "card" else dict((c[0], c[1]) for c in CHARTS).get(key)
    if kind == "card" and key in CARD_TEST:
        test = CARD_TEST[key]
    elif kind == "chart" and key in CHART_FIELD:
        test = lambda r: _label_of(r, CHART_FIELD[key]) == label  # noqa: E731
    elif kind == "chart" and key == "by_year":
        test = lambda r: str(r["dev_year"]) == label  # noqa: E731
    elif kind == "chart" and key == "completeness":
        test = lambda r: _bucket(r.get("completeness")) == label  # noqa: E731
    elif kind == "chart" and key == "objectives_linked":
        yes = label == "مرتبطة بأهداف"
        test = lambda r: (bool(r["objectives"]) or r["has_measurable_objectives"] is True) == yes  # noqa: E731
    elif kind == "chart" and key == "assessment_tools":
        want = {"تتوفر أداة تقييم": True, "لا تتوفر": False}.get(label)
        test = lambda r: r["has_assessment"] is want  # noqa: E731
    else:
        return set(), ""
    if kind == "chart" and label:
        title = f"{title}: {label}"
    return {r["id"] for r in rows if test(r)}, title or ""
