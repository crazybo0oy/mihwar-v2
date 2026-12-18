"""2.0.0-b4: change & improvement requests (process 3) on a scenario card.

Every route checks a permission first (require_permission), then the user's right to see THAT scenario, then the
fine-grained rule in services/changes.py (status, size, separation of duties)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.scenario import Scenario
from app.schemas.changes import ChangeAction, ChangeClose, ChangeFromEvaluation, ChangeIn, ChangeStudy, ChangeUpdate
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access
from app.services import changes as svc

router = APIRouter(prefix="/scenarios/{scenario_id}/changes", tags=["طلبات التعديل والتحسين"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")
MANAGE = "changes.manage"
DECIDE = ("changes.manage", "changes.approve")


def _get(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


def _out(db, s, cr, cu):
    return svc.detail(db, s, cr, cu)


@router.post("", status_code=201, summary="تسجيل طلب تعديل أو تحسين")
def register(scenario_id: UUID, data: ChangeIn, request: Request, cu: CurrentUser = Depends(require_permission(MANAGE)),
             db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _out(db, s, svc.register(db, s, data, cu, client_ip(request)), cu)


@router.post("/from-evaluation", status_code=201, summary="إنشاء طلب تعديل من فجوة أو من التوصية النهائية للتقييم")
def from_evaluation(scenario_id: UUID, data: ChangeFromEvaluation, request: Request,
                    cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _out(db, s, svc.from_evaluation(db, s, data, cu, client_ip(request)), cu)


@router.get("/{change_id}", summary="تفاصيل طلب التعديل: الدراسة والقرار والسجل والجاهزية للإغلاق")
def detail(scenario_id: UUID, change_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
           db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return svc.detail(db, s, svc.get_cr(db, s, change_id), cu)


@router.put("/{change_id}", summary="تعديل بيانات طلب التعديل (لا يغير الحالة)")
def update(scenario_id: UUID, change_id: UUID, data: ChangeUpdate, request: Request,
           cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _out(db, s, svc.update_request(db, s, change_id, data, cu, client_ip(request)), cu)


@router.put("/{change_id}/study", summary="دراسة الأثر وتحديد حجم التعديل")
def study(scenario_id: UUID, change_id: UUID, data: ChangeStudy, request: Request,
          cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _out(db, s, svc.save_study(db, s, change_id, data, cu, client_ip(request)), cu)


@router.post("/{change_id}/action", summary="إجراء على طلب التعديل: دراسة، اعتماد، رفض، تأجيل، استئناف، بدء، إلغاء")
def action(scenario_id: UUID, change_id: UUID, data: ChangeAction, request: Request,
           cu: CurrentUser = Depends(require_permission(*DECIDE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _out(db, s, svc.act(db, s, change_id, data, cu, client_ip(request)), cu)


@router.post("/{change_id}/close", summary="إغلاق طلب التعديل: إصدار جديد للسيناريو وتسليم اختياري")
def close(scenario_id: UUID, change_id: UUID, data: ChangeClose, request: Request,
          cu: CurrentUser = Depends(require_permission(MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return _out(db, s, svc.close(db, s, change_id, data, cu, client_ip(request)), cu)
