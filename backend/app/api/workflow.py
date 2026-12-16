"""Review workflow on a scenario card: transitions, comments, field flags, section verification, review queue."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFound
from app.models.identity import User
from app.models.scenario import Scenario
from app.models.workflow import ReviewComment, WorkflowHistory
from app.schemas.workflow import CommentIn, FlagIn, ResolveIn, TransitionIn, VerifyIn
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access, completeness
from app.services import scenarios as scen
from app.services import workflow as svc

router = APIRouter(tags=["المراجعة والاعتماد"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")


def _scenario(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


@router.post("/scenarios/{scenario_id}/workflow", summary="إرسال أو إعادة أو رفع أو اعتماد أو إعادة فتح")
def transition(scenario_id: UUID, data: TransitionIn, request: Request,
               cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = svc.transition(db, _scenario(db, cu, scenario_id), data.action, data.comment, data.version, cu,
                       client_ip(request))
    return scen.build_card(db, s, cu)


@router.get("/scenarios/{scenario_id}/completeness", summary="نسب الاكتمال والتحقق والحقول الناقصة")
def get_completeness(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                     db: Session = Depends(get_db)):
    return completeness.compute(db, _scenario(db, cu, scenario_id))


@router.post("/scenarios/{scenario_id}/field-flags", summary="تحديد حقل غير متوفر أو لا ينطبق")
def set_flag(scenario_id: UUID, data: FlagIn, request: Request,
             cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.set_flag(db, s, data, cu, client_ip(request))
    return completeness.compute(db, s)


@router.post("/scenarios/{scenario_id}/verifications", summary="تأكيد التحقق من قسم")
def verify(scenario_id: UUID, data: VerifyIn, request: Request,
           cu: CurrentUser = Depends(require_permission("workflow.review")), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.verify_section(db, s, data.section_code, data.verified, cu, client_ip(request))
    return completeness.compute(db, s)


@router.post("/scenarios/{scenario_id}/comments", status_code=201, summary="إضافة ملاحظة مراجعة")
def add_comment(scenario_id: UUID, data: CommentIn, request: Request,
                cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    svc.add_comment(db, s, data, cu, client_ip(request))
    return svc.comments(db, s)


@router.post("/scenarios/{scenario_id}/comments/{comment_id}/resolve", summary="معالجة ملاحظة")
def resolve(scenario_id: UUID, comment_id: UUID, data: ResolveIn, request: Request,
            cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    c = db.get(ReviewComment, comment_id)
    if c is None or c.scenario_id != s.id or c.archived_at is not None:
        raise NotFound("الملاحظة غير موجودة.")
    svc.resolve_comment(db, s, c, data.resolved, cu, client_ip(request))
    return svc.comments(db, s)


@router.get("/review-queue", summary="بطاقات المراجعة والاعتماد")
def review_queue(status: str = Query("pending_review", pattern="^(pending_review|returned|approved)$"),
                 page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                 cu: CurrentUser = Depends(require_permission("workflow.review", "workflow.approve")),
                 db: Session = Depends(get_db)):
    qy = select(Scenario).where(Scenario.archived_at.is_(None), Scenario.data_status == status,
                                access.visibility_filter(cu))
    total = db.scalar(select(func.count()).select_from(qy.subquery())) or 0
    rows = list(db.scalars(qy.order_by(Scenario.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)))
    items = []
    for s in rows:
        last = db.execute(select(WorkflowHistory, User.full_name).join(User, User.id == WorkflowHistory.user_id)
                          .where(WorkflowHistory.scenario_id == s.id).order_by(WorkflowHistory.occurred_at.desc())
                          .limit(1)).first()
        forwarded = last is not None and last[0].action == "forward"
        c = completeness.compute(db, s)
        open_comments = db.scalar(select(func.count()).select_from(ReviewComment).where(
            ReviewComment.scenario_id == s.id, ReviewComment.resolved_at.is_(None),
            ReviewComment.archived_at.is_(None))) or 0
        items.append({
            "id": str(s.id), "reference_no": s.reference_no, "name_ar": s.name_ar, "data_status": s.data_status,
            "is_demo": s.is_demo, "completeness_pct": c["overall_pct"], "verified_pct": c["verified_pct"],
            "missing_count": len(c["missing"]), "open_comments": open_comments, "forwarded": forwarded,
            "last_action": last[0].action if last else None, "last_action_by": last[1] if last else None,
            "last_action_at": last[0].occurred_at.isoformat() if last else None,
            "last_comment": last[0].comment if last else None,
        })
    return {"items": items, "total": total, "page": page, "page_size": page_size}
