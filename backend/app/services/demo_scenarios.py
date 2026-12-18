"""Demo scenarios (phase 2): 20 fictional, generic training scenarios flagged is_demo.

Content is invented and non-sensitive (generic safety / service / training topics). Demo scenarios
use their own reference prefix (DEMO-SC-...) so they never consume real reference numbers.
"""
import random
import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.organization import Department, ReferenceData
from app.models.scenario import (
    Scenario, ScenarioAdministrative, ScenarioDesign, ScenarioDevice, ScenarioImpactRecord, ScenarioObjective,
    ScenarioResults, ScenarioScene, ScenarioSkill, ScenarioTechnical, ScenarioTraining, ScenarioUsageProfile,
    ScenarioUsageRecord,
)
from app.services.lifecycle import STAGE_BY_STATUS
from app.services.scenarios import _search_text

DEMO_PREFIX = "DEMO-SC"

DEMO_REFERENCE = {
    "scenario_category": [("demo-cat-safety", "السلامة والطوارئ"), ("demo-cat-service", "خدمة المتعاملين"),
                          ("demo-cat-ops", "العمليات الميدانية"), ("demo-cat-lead", "القيادة واتخاذ القرار")],
    "entity": [("demo-ent-1", "جهة تجريبية – إدارة التدريب"), ("demo-ent-2", "جهة تجريبية – الخدمات"),
               ("demo-ent-3", "جهة تجريبية – العمليات"), ("demo-ent-4", "جهة تجريبية – الموارد البشرية")],
    "target_group": [("demo-tg-new", "المنتسبون الجدد"), ("demo-tg-field", "الفرق الميدانية"),
                     ("demo-tg-lead", "القيادات الإشرافية")],
    "skill": [("demo-sk-comm", "التواصل الفعال"), ("demo-sk-decide", "اتخاذ القرار تحت الضغط"),
              ("demo-sk-first", "الإسعافات الأولية"), ("demo-sk-evac", "إدارة الإخلاء")],
    "course": [("demo-co-basic", "الدورة التأسيسية (تجريبية)"), ("demo-co-adv", "الدورة المتقدمة (تجريبية)")],
    "device": [("demo-dev-hmd", "نظارة واقع افتراضي مستقلة"), ("demo-dev-pc", "حاسوب محاكاة عالي الأداء"),
               ("demo-dev-tab", "جهاز لوحي")],
}

SUBCATS = {"demo-cat-safety": [("demo-sub-fire", "مكافحة الحريق"), ("demo-sub-evac", "الإخلاء")],
           "demo-cat-service": [("demo-sub-counter", "خدمة الكاونتر")],
           "demo-cat-ops": [("demo-sub-patrol", "الدوريات"), ("demo-sub-traffic", "تنظيم الحركة")]}

TOPICS = [
    ("إخلاء مبنى إداري عند الطوارئ", "Office Building Evacuation", "demo-cat-safety", "demo-sub-evac"),
    ("التعامل مع حريق في مستودع", "Warehouse Fire Response", "demo-cat-safety", "demo-sub-fire"),
    ("الإسعافات الأولية في موقع حادث", "First Aid at an Incident Scene", "demo-cat-safety", None),
    ("استقبال متعامل غاضب", "Handling an Upset Customer", "demo-cat-service", "demo-sub-counter"),
    ("خدمة متعامل من أصحاب الهمم", "Serving People of Determination", "demo-cat-service", "demo-sub-counter"),
    ("تنظيم حركة السير عند تقاطع مزدحم", "Busy Intersection Traffic Control", "demo-cat-ops", "demo-sub-traffic"),
    ("دورية ليلية في منطقة سكنية", "Night Patrol in a Residential Area", "demo-cat-ops", "demo-sub-patrol"),
    ("إدارة الحشود في فعالية عامة", "Crowd Management at a Public Event", "demo-cat-ops", None),
    ("اتخاذ القرار في غرفة العمليات", "Operations Room Decision Making", "demo-cat-lead", None),
    ("قيادة فريق في موقف طارئ", "Leading a Team in an Emergency", "demo-cat-lead", None),
    ("التعامل مع تسرب مادة كيميائية", "Chemical Spill Response", "demo-cat-safety", None),
    ("إنقاذ محتجزين في مصعد", "Elevator Rescue", "demo-cat-safety", None),
    ("استجابة أولية لحادث مروري", "Initial Response to a Road Accident", "demo-cat-ops", "demo-sub-traffic"),
    ("التواصل مع متعامل لا يتحدث العربية", "Communicating Across Languages", "demo-cat-service", None),
    ("تفتيش مركبة وفق الإجراءات", "Procedural Vehicle Inspection", "demo-cat-ops", "demo-sub-patrol"),
    ("إدارة اجتماع أزمة", "Crisis Meeting Management", "demo-cat-lead", None),
    ("التعامل مع طرد مشبوه (محاكاة عامة)", "Suspicious Package Drill", "demo-cat-safety", None),
    ("بلاغ مفقود في مركز تسوق", "Missing Person in a Mall", "demo-cat-ops", None),
    ("تقييم مخاطر موقع قبل فعالية", "Pre-Event Site Risk Assessment", "demo-cat-lead", None),
    ("مهارات المقابلة الأولى مع المتعامل", "First Interview Skills", "demo-cat-service", None),
]

STATUS_MIX = ["active"] * 9 + ["in_development"] * 3 + ["in_testing"] * 2 + ["needs_update"] * 2 + \
             ["suspended", "out_of_service", "inactive", "unverified"]
DATA_MIX = ["in_progress"] * 8 + ["not_started"] * 4 + ["pending_review"] * 3 + ["returned"] * 2 + ["approved"] * 3


def _ref_items(db: Session) -> dict[str, dict[str, ReferenceData]]:
    """Create (or reactivate) the demo reference items; return {category: {code: item}} incl. system ones."""
    existing = {(r.category, r.code): r for r in db.scalars(select(ReferenceData))}

    def ensure(category, code, name, parent=None, order=0):
        r = existing.get((category, code))
        if r is None:
            r = ReferenceData(category=category, code=code, name_ar=name, is_demo=True, sort_order=order,
                              parent_id=parent.id if parent else None)
            db.add(r)
            db.flush()
            existing[(category, code)] = r
        elif r.is_demo:
            r.is_active, r.archived_at, r.archived_by = True, None, None
        return r

    for category, items in DEMO_REFERENCE.items():
        for i, (code, name) in enumerate(items):
            ensure(category, code, name, order=500 + i)
    for parent_code, subs in SUBCATS.items():
        parent = existing[("scenario_category", parent_code)]
        for i, (code, name) in enumerate(subs):
            ensure("scenario_subcategory", code, name, parent, 500 + i)
    out: dict[str, dict[str, ReferenceData]] = {}
    for (cat, code), r in existing.items():
        out.setdefault(cat, {})[code] = r
    return out


def seed_demo_scenarios(db: Session, year: int | None = None) -> int:
    refs = _ref_items(db)
    existing = list(db.scalars(select(Scenario).where(Scenario.is_demo.is_(True))))
    if existing:
        for s in existing:
            s.archived_at, s.archived_by = None, None
        db.flush()
        return len(existing)

    rnd = random.Random(2026)
    year = year or date.today().year
    deps = {d.code: d for d in db.scalars(select(Department).where(Department.code.like("DEMO-%")))}
    R = lambda cat, code: refs[cat][code].id  # noqa: E731
    pick = lambda cat: rnd.choice([r for r in refs[cat].values() if r.is_active]).id  # noqa: E731
    techs = ["vr", "vr", "vr", "ar", "mr", "desktop_sim", "video_360", "web_sim"]
    engines = {"vr": "unity", "ar": "unity", "mr": "unreal", "desktop_sim": "unity", "video_360": "other", "web_sim": "webxr"}

    for i, (name_ar, name_en, cat, sub) in enumerate(TOPICS):
        status = STATUS_MIX[i]
        data_status = DATA_MIX[(i * 7) % len(DATA_MIX)]
        start = date(year - 1 - (i % 3), 1 + (i * 5) % 12, 1 + (i * 3) % 27)
        end = start + timedelta(days=90 + 15 * (i % 8)) if status not in ("in_development",) else None
        s = Scenario(
            reference_no=f"{DEMO_PREFIX}-{year}-{i + 1:04d}", name_ar=f"تجريبي – {name_ar}", name_en=f"[Demo] {name_en}",
            description=f"سيناريو تجريبي لأغراض العرض والاختبار فقط: {name_ar}. لا يمثل بيانات حقيقية.",
            main_category_id=R("scenario_category", cat), sub_category_id=R("scenario_subcategory", sub) if sub else None,
            training_type_id=pick("training_type"), simulation_type_id=pick("simulation_type"),
            operational_status_id=R("operational_status", status), created_on=start - timedelta(days=20),
            dev_start_date=start, dev_end_date=end, first_run_date=end + timedelta(days=14) if end and status == "active" else None,
            keywords="تجريبي، محاكاة، تدريب", data_status=data_status, is_demo=True,
            origin="inventory", lifecycle_stage=STAGE_BY_STATUS.get(status, "in_service"),
        )
        s.search_text = _search_text(s)
        db.add(s)
        db.flush()
        if i % 5 == 4:  # a few demo scenarios stay at basic data only, to show incompleteness
            continue
        tech = techs[i % len(techs)]
        db.add(ScenarioAdministrative(
            scenario_id=s.id, requesting_entity_id=pick("entity"), beneficiary_entity_id=pick("entity"),
            sector_id=deps["DEMO-SEC-1"].id if deps else None, department_id=deps["DEMO-DEP-1"].id if deps else None,
            section_id=deps["DEMO-SEC-TR"].id if deps else None, owner_name="مالك تجريبي",
            responsible_name="مسؤول تجريبي", developer_entity="فريق التطوير الداخلي (تجريبي)",
            development_type=rnd.choice(["internal", "internal", "external", "joint"]),
            estimated_cost=Decimal(rnd.randrange(40, 400) * 1000) if i % 3 else None,
            actual_cost=Decimal(rnd.randrange(40, 400) * 1000) if i % 4 == 0 else None))
        db.add(ScenarioTraining(
            scenario_id=s.id, training_need=f"رفع جاهزية المتدربين في: {name_ar} (بيانات تجريبية).",
            target_group_id=pick("target_group"), duration_hours=Decimal(rnd.choice([1, 2, 3, 4])),
            trainees_per_session=rnd.choice([1, 2, 4, 6]), has_trainer_guide=i % 2 == 0, has_trainee_guide=i % 3 == 0,
            has_approved_reference=i % 4 != 1, has_sop=i % 2 == 1))
        for k, txt in enumerate(["تطبيق الإجراء الصحيح بالتسلسل", "اتخاذ القرار المناسب خلال الزمن المحدد"][: 1 + i % 2]):
            db.add(ScenarioObjective(scenario_id=s.id, objective_text=txt, is_measurable=k == 0, sort_order=k))
        db.add(ScenarioSkill(scenario_id=s.id, skill_id=pick("skill"), sort_order=0))
        db.add(ScenarioDesign(
            scenario_id=s.id, has_id_document=i % 3 != 2, has_tna_document=i % 2 == 0, has_storyboard=i % 3 == 0,
            scenes_count=rnd.randint(3, 9), interactivity_level=rnd.choice(["low", "medium", "high"]),
            has_decision_points=i % 2 == 0, has_feedback=True, has_scoring=i % 3 != 1, allows_retry=True))
        db.add(ScenarioScene(scenario_id=s.id, title="المشهد الافتتاحي والتهيئة", sort_order=0))
        db.add(ScenarioTechnical(
            scenario_id=s.id, technology_id=R("technology", tech), engine_id=R("dev_engine", engines[tech]),
            scenario_version=f"1.{i % 4}", supports_arabic=True, supports_english=i % 2 == 0,
            works_offline=tech != "web_sim", multi_user=i % 4 == 0, devices_available=rnd.randint(2, 12),
            has_source_files=i % 4 != 3, has_technical_docs=i % 3 == 0, has_operation_manual=i % 2 == 0,
            last_update_date=(end or start) + timedelta(days=120) if end else None))
        db.add(ScenarioDevice(scenario_id=s.id, device_id=pick("device"), quantity=rnd.randint(2, 10), sort_order=0))
        if status in ("active", "needs_update", "suspended"):
            db.add(ScenarioUsageProfile(scenario_id=s.id, run_locations="قاعة المحاكاة التجريبية",
                                        has_run_schedule=status == "active"))
            for m in range(1, 7 if status == "active" else 3):
                sessions = rnd.randint(2, 12)
                db.add(ScenarioUsageRecord(
                    scenario_id=s.id, record_type="monthly", period_start=date(year, m, 1),
                    period_end=date(year, m, 28), sessions_count=sessions, runs_count=sessions * rnd.randint(2, 5),
                    trainees_count=sessions * rnd.randint(3, 8), trainers_count=rnd.randint(1, 3),
                    training_hours=Decimal(sessions * rnd.choice([1, 2])), notes="سجل تجريبي"))
            if i % 2 == 0:
                pre = rnd.randint(45, 65)
                db.add(ScenarioResults(
                    scenario_id=s.id, has_assessment=True, has_pre_test=True, has_post_test=True,
                    assessed_count=rnd.randint(20, 80), pre_test_avg=Decimal(pre), post_test_avg=Decimal(pre + rnd.randint(10, 30)),
                    pass_rate=Decimal(rnd.randint(70, 98)), trainee_satisfaction=Decimal(rnd.randint(75, 96)),
                    data_source="نتائج اختبارات تجريبية", measurement_period=str(year), evidence="تقرير تجريبي"))
                db.add(ScenarioImpactRecord(
                    scenario_id=s.id, record_kind=["output", "outcome", "impact"][i % 3], impact_area="time_saving",
                    description="انخفاض زمن تنفيذ الإجراء لدى المتدربين (قيمة تجريبية)", value_amount=Decimal(rnd.randint(5, 25)),
                    value_unit="%", evidence="مقارنة تجريبية بين القياس القبلي والبعدي", data_source="بيانات تجريبية"))
    db.flush()
    return len(TOPICS)


def remove_demo_scenarios(db: Session) -> dict:
    now = utcnow()
    scen = list(db.scalars(select(Scenario).where(Scenario.is_demo.is_(True), Scenario.archived_at.is_(None))))
    for s in scen:
        s.archived_at = now
    refs = list(db.scalars(select(ReferenceData).where(ReferenceData.is_demo.is_(True), ReferenceData.archived_at.is_(None))))
    for r in refs:
        r.is_active, r.archived_at = False, now
    return {"scenarios": len(scen), "reference_items": len(refs)}


def seed_demo_assignments(db: Session, users: dict) -> int:
    """Demo assignments in varied states, consistent with each demo scenario's data status (phase 3)."""
    from app.models.workflow import Approval, Assignment, AssignmentSection, WorkflowHistory
    from app.services.workflow import next_assignment_no, today_local

    if db.scalar(select(Assignment.id).where(Assignment.is_demo.is_(True)).limit(1)):
        for a in db.scalars(select(Assignment).where(Assignment.is_demo.is_(True))):
            a.archived_at, a.archived_by = None, None
        return 0
    head, prog, emp, rev = users["demo.head"], users["demo.programmer"], users["demo.employee"], users["demo.reviewer"]
    status_map = {"not_started": "new", "in_progress": "in_progress", "pending_review": "submitted",
                  "returned": "returned", "approved": "completed"}
    today = today_local()
    scenarios = list(db.scalars(select(Scenario).where(Scenario.is_demo.is_(True), Scenario.archived_at.is_(None))
                                .order_by(Scenario.reference_no)))
    count = 0
    for i, s in enumerate(scenarios[:14]):
        st = status_map[s.data_status]
        plans = [(prog, ["technical", "attachments"]), (emp, ["administrative", "training", "usage"])]
        if i % 3 == 0:
            plans.append((rev, ["review"]))
        for j, (user, sections) in enumerate(plans):
            due = today + timedelta(days=(i * 3 + j * 2) % 25 - 6)
            a = Assignment(assignment_no=next_assignment_no(db), scenario_id=s.id, assignee_id=user.id,
                           description="تكليف تجريبي لاستكمال بيانات السيناريو", assigned_on=today - timedelta(days=20),
                           due_date=due, priority=["urgent", "high", "medium", "low"][(i + j) % 4], status=st,
                           created_by=head.id, updated_by=head.id, is_demo=True,
                           completed_at=utcnow() if st == "completed" else None,
                           reviewer_notes="يرجى استكمال الحقول الناقصة (ملاحظة تجريبية)" if st == "returned" else None)
            db.add(a)
            db.flush()
            for sec in sections:
                db.add(AssignmentSection(assignment_id=a.id, section_code=sec))
            count += 1
        if s.data_status in ("pending_review", "returned", "approved"):
            db.add(WorkflowHistory(scenario_id=s.id, action="submit", from_status="in_progress",
                                   to_status="pending_review", user_id=emp.id, comment="إرسال تجريبي"))
        if s.data_status == "returned":
            db.add(WorkflowHistory(scenario_id=s.id, action="return", from_status="pending_review", to_status="returned",
                                   user_id=rev.id, comment="يرجى استكمال الحقول الناقصة (ملاحظة تجريبية)"))
        if s.data_status == "approved":
            db.add(WorkflowHistory(scenario_id=s.id, action="approve", from_status="pending_review",
                                   to_status="approved", user_id=head.id, comment="اعتماد تجريبي"))
            db.add(Approval(scenario_id=s.id, approved_by=head.id, comment="اعتماد تجريبي"))
    db.flush()
    return count


def remove_demo_assignments(db: Session) -> int:
    from app.models.workflow import Assignment
    now = utcnow()
    rows = list(db.scalars(select(Assignment).where(Assignment.is_demo.is_(True), Assignment.archived_at.is_(None))))
    for a in rows:
        a.archived_at = now
    return len(rows)


# ------------------------------------------------------------------ phase 4 demo: evaluations and improvements
DEMO_GAPS = [
    ("data", "medium", "بطاقة السيناريو تفتقد وثائق التشغيل والصيانة", "لم توثق الوثائق عند التسليم",
     "صعوبة التشغيل عند غياب المطور", "إعداد دليل تشغيل ودليل صيانة مختصرين", "فريق الدعم الفني"),
    ("instructional", "high", "الأهداف التدريبية غير قابلة للقياس", "غياب تحليل احتياجات موثق",
     "تعذر قياس نتائج التدريب", "إعادة صياغة الأهداف وفق معايير قابلة للقياس", "فريق التصميم التعليمي"),
    ("assessment", "high", "لا يوجد اختبار قبلي وبعدي", "لم تصمم أداة تقييم مع السيناريو",
     "لا تتوفر بيانات عن أثر التدريب", "تصميم اختبار قبلي وبعدي قصير مرتبط بالأهداف", "فريق التقييم"),
    ("technical", "critical", "الاعتماد على ترخيص منتهي لمحرك التطوير", "عدم تجديد الترخيص",
     "توقف التحديثات والتعديلات", "تجديد الترخيص أو ترحيل المشروع إلى إصدار مدعوم", "فريق التطوير"),
    ("operational", "low", "لا يوجد جدول تشغيل معتمد", "التشغيل حسب الطلب",
     "انخفاض معدل الاستخدام", "إعداد جدول تشغيل شهري بالتنسيق مع الدورات", "منسق التدريب"),
]
DEMO_RECS = ["continue", "update_content", "improve_design", "improve_technical", "further_study", "continue",
             "redevelop", "improve_design", "retire", "continue", "update_content", "improve_technical"]


def seed_demo_evaluations(db: Session, users: dict) -> dict:
    """Demo evaluations (approved and draft), gaps, opportunities and recommendations for demo scenarios."""
    from app.services.changes import next_change_no
    from app.models.evaluation import (
        EvaluationScore, ImprovementOpportunity, ScenarioEvaluation, ScenarioGap, ScenarioRecommendation,
    )
    from app.services import evaluations as ev_svc
    from app.services.workflow import today_local

    if db.scalar(select(ScenarioEvaluation.id).where(ScenarioEvaluation.is_demo.is_(True)).limit(1)):
        for model in (ScenarioEvaluation, ScenarioGap, ImprovementOpportunity, ScenarioRecommendation):
            for r in db.scalars(select(model).where(model.is_demo.is_(True), model.archived_by.is_(None))):
                r.archived_at = None
        return {"evaluations": 0, "gaps": 0, "opportunities": 0, "recommendations": 0}
    head = users["demo.head"]
    rng = random.Random(4)
    today = today_local()
    set_no = ev_svc.current_set_no(db)
    crits = ev_svc.criteria_of_set(db, set_no)
    gap_types = {r.code: r for r in db.scalars(select(ReferenceData).where(ReferenceData.category == "gap_type"))}
    prios = {r.code: r for r in db.scalars(select(ReferenceData).where(ReferenceData.category == "priority"))}
    scenarios = list(db.scalars(select(Scenario).where(Scenario.is_demo.is_(True), Scenario.archived_at.is_(None))
                                .order_by(Scenario.reference_no)))
    n = {"evaluations": 0, "gaps": 0, "opportunities": 0, "recommendations": 0}
    now = utcnow()
    for i, s in enumerate(scenarios[:15]):
        status = "draft" if i % 5 == 4 else "approved"
        e = ScenarioEvaluation(evaluation_no=ev_svc.next_evaluation_no(db, demo=True), scenario_id=s.id,
                               set_no=set_no, status=status, created_by=head.id, updated_by=head.id, is_demo=True,
                               summary="تقييم تجريبي للوضع الراهن" if status == "approved" else None)
        db.add(e)
        db.flush()
        rows = []
        for j, c in enumerate(crits):
            roll = rng.random()
            if status == "draft" and j >= 4:
                state, score = "not_evaluated", None
            elif roll < 0.08:
                state, score = "not_applicable", None
            elif roll < 0.15 and i % 3 == 0:
                state, score = "not_evaluated", None
            else:
                state, score = "scored", max(1, min(5, round(rng.gauss(3.2 + (i % 4) * 0.3, 1))))
            rows.append((state, score, c["weight"]))
            db.add(EvaluationScore(evaluation_id=e.id, criterion_version_id=uuid.UUID(c["version_id"]), state=state, score=score,
                                   justification=f"مبرر تجريبي: {ev_svc.LEVELS[score]}" if score else None,
                                   evidence="مراجعة بطاقة السيناريو والوثائق المرفقة (تجريبي)" if score else None,
                                   evaluated_by=head.id if state != "not_evaluated" else None,
                                   evaluated_at=now if state != "not_evaluated" else None))
        if status == "approved":
            res = ev_svc.compute(rows)
            e.result_score, e.result_pct, e.coverage_pct = Decimal(str(res["result_score"])), res["result_pct"], \
                res["coverage_pct"]
            e.approved_by, e.approved_at, e.is_current = head.id, now - timedelta(days=200 - i * 10), True
            e.next_review_date = today + timedelta(days=[-10, 7, 60, 120, 200][i % 5] + i)
        n["evaluations"] += 1
        if i >= 12:
            continue
        for k in range(1 + i % 3):
            code, sev, desc, cause, impact, opp, resp = DEMO_GAPS[(i + k) % len(DEMO_GAPS)]
            g = ScenarioGap(scenario_id=s.id, gap_type_id=gap_types[code].id, description=desc, cause=cause,
                            impact=impact, severity=sev, created_by=head.id, updated_by=head.id, is_demo=True)
            db.add(g)
            db.flush()
            n["gaps"] += 1
            st = ["proposed", "approved", "in_progress", "completed", "deferred"][(i + k) % 5]
            pr = {"critical": "urgent", "high": "high", "medium": "medium", "low": "low"}[sev]
            db.add(ImprovementOpportunity(
                scenario_id=s.id, gap_id=g.id, opportunity=opp, proposed_action="خطة عمل تجريبية من ثلاث خطوات",
                priority_id=prios[pr].id, responsible=resp, target_date=today + timedelta(days=(i * 7 + k * 11) % 90 - 20),
                estimated_cost=Decimal(str(2000 + 1500 * ((i + k) % 4))) if (i + k) % 2 == 0 else None,
                resources="فريق داخلي" if k % 2 == 0 else "دعم من الجهة المطورة", status=st,
                outcome="نتيجة تنفيذ تجريبية موثقة" if st == "completed" else None,
                completed_on=today - timedelta(days=5) if st == "completed" else None,
                urgent_sent_at=now, created_by=head.id, updated_by=head.id, is_demo=True,
                request_no=next_change_no(db, demo=True), source="evaluation", change_type="other",
                change_size="minor" if st != "proposed" else None))
            n["opportunities"] += 1
        rec = DEMO_RECS[i % len(DEMO_RECS)]
        db.add(ScenarioRecommendation(
            scenario_id=s.id, recommendation=rec, priority_id=prios[["low", "medium", "high", "urgent"][i % 4]].id,
            justification="توصية تجريبية مبنية على نتيجة التقييم والفجوات المسجلة", created_by=head.id,
            updated_by=head.id, is_demo=True))
        n["recommendations"] += 1
    db.flush()
    return n


def remove_demo_evaluations(db: Session) -> dict:
    from app.models.evaluation import ImprovementOpportunity, ScenarioEvaluation, ScenarioGap, ScenarioRecommendation
    now = utcnow()
    out = {}
    for key, model in (("evaluations", ScenarioEvaluation), ("gaps", ScenarioGap),
                       ("opportunities", ImprovementOpportunity), ("recommendations", ScenarioRecommendation)):
        rows = list(db.scalars(select(model).where(model.is_demo.is_(True), model.archived_at.is_(None))))
        for r in rows:
            r.archived_at = now
        out[key] = len(rows)
    return out
