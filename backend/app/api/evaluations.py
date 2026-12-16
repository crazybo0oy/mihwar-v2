"""Current-state evaluation (tab 8), evaluation criteria and weights, evaluation module list."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.scenario import Scenario
from app.schemas.evaluation import CriteriaSetIn, EvaluationApprove, EvaluationCreate, EvaluationUpdate, VersionIn
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access
from app.services import evaluations as svc

router = APIRouter(tags=["تقييم الوضع الراهن"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")


def _scenario(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


@router.get("/evaluation-criteria", summary="معايير التقييم الحالية وإصداراتها")
def criteria(cu: CurrentUser = Depends(require_permission(*VIEW, "evaluations.criteria")),
             db: Session = Depends(get_db)):
    return svc.criteria_overview(db)


@router.get("/evaluation-criteria/sets/{set_no}", summary="معايير إصدار سابق")
def criteria_set(set_no: int, cu: CurrentUser = Depends(require_permission(*VIEW, "evaluations.criteria")),
                 db: Session = Depends(get_db)):
    return {"set_no": set_no, "criteria": svc.criteria_of_set(db, set_no)}


@router.put("/evaluation-criteria", summary="حفظ إصدار جديد من المعايير والأوزان")
def save_criteria(data: CriteriaSetIn, request: Request,
                  cu: CurrentUser = Depends(require_permission("evaluations.criteria")),
                  db: Session = Depends(get_db)):
    return svc.save_criteria(db, data, cu, client_ip(request))


@router.get("/evaluations", summary="قائمة تقييم الوضع الراهن لكل السيناريوهات")
def list_evaluations(q: str | None = Query(None, max_length=200),
                     state: str | None = Query(None, pattern="^(none|draft|approved)$"),
                     review: str | None = Query(None, pattern="^(due_soon|overdue)$"),
                     level: int | None = Query(None, ge=1, le=5),
                     sort: str = Query("reference_no", max_length=30),
                     page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                     cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.list_evaluations(db, cu, q=q, state=state, review=review, level=level, sort=sort, page=page,
                                page_size=page_size)


@router.get("/scenarios/{scenario_id}/evaluations", summary="تقييمات السيناريو: المسودة والمعتمد والسجل")
def scenario_evaluations(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                         db: Session = Depends(get_db)):
    return svc.scenario_evaluations(db, _scenario(db, cu, scenario_id), cu)


@router.post("/scenarios/{scenario_id}/evaluations", status_code=201, summary="بدء تقييم جديد")
def create_evaluation(scenario_id: UUID, data: EvaluationCreate, request: Request,
                      cu: CurrentUser = Depends(require_permission("evaluations.manage")),
                      db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    ev = svc.create_evaluation(db, s, data.from_previous, cu, client_ip(request))
    return svc.evaluation_out(db, ev)


@router.get("/evaluations/{evaluation_id}", summary="تقييم بالتفصيل")
def get_evaluation(evaluation_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                   db: Session = Depends(get_db)):
    ev, _ = svc.get_evaluation(db, cu, evaluation_id)
    return svc.evaluation_out(db, ev)


@router.put("/evaluations/{evaluation_id}", summary="حفظ مسودة التقييم")
def update_evaluation(evaluation_id: UUID, data: EvaluationUpdate, request: Request,
                      cu: CurrentUser = Depends(require_permission("evaluations.manage")),
                      db: Session = Depends(get_db)):
    ev, s = svc.get_evaluation(db, cu, evaluation_id)
    svc.update_evaluation(db, ev, s, data, cu, client_ip(request))
    return svc.evaluation_out(db, ev)


@router.post("/evaluations/{evaluation_id}/approve", summary="اعتماد التقييم")
def approve_evaluation(evaluation_id: UUID, data: EvaluationApprove, request: Request,
                       cu: CurrentUser = Depends(require_permission("evaluations.manage")),
                       db: Session = Depends(get_db)):
    ev, s = svc.get_evaluation(db, cu, evaluation_id)
    svc.approve_evaluation(db, ev, s, data, cu, client_ip(request))
    return svc.evaluation_out(db, ev)


@router.post("/evaluations/{evaluation_id}/discard", summary="إلغاء مسودة التقييم")
def discard(evaluation_id: UUID, data: VersionIn, request: Request,
            cu: CurrentUser = Depends(require_permission("evaluations.manage")), db: Session = Depends(get_db)):
    ev, s = svc.get_evaluation(db, cu, evaluation_id)
    svc.discard_draft(db, ev, s, data.version, cu, client_ip(request))
    return {"ok": True}
