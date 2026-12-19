"""2.0.0-b2: "Development" card tab - meetings, project plan and phase tests, handover, version log.

Every route checks a permission first (require_permission), then the user's right to see THAT scenario, then
the fine-grained rule in services/development.py.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.scenario import Scenario
from app.schemas.development import (
    ArchiveIn, HandoverIn, MeetingClose, MeetingIn, MeetingUpdate, PhaseIn, PhaseTestIn, PhaseUpdate, PlanIn,
)
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access
from app.services import development as svc

router = APIRouter(prefix="/scenarios/{scenario_id}", tags=["التطوير والتسليم"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")
MEETING = ("development.manage", "acceptance.record")
MANAGE = ("development.manage",)


def _get(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


CR = Query(None, description="2.0.0-b4: change request the records belong to (empty = initial development)")


def _out(db, s, cu, cr=None):
    return svc.payload(db, s, cu, cr)


@router.get("/development", summary="تبويب التطوير: الاجتماعات والخطة والتسليم والإصدارات")
def get_development(scenario_id: UUID, change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*VIEW)),
                    db: Session = Depends(get_db)):
    return _out(db, _get(db, cu, scenario_id), cu, change_req_id)


@router.get("/versions", summary="سجل إصدارات السيناريو")
def get_versions(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.versions(db, _get(db, cu, scenario_id))


@router.post("/meetings", status_code=201, summary="تسجيل اجتماع")
def create_meeting(scenario_id: UUID, data: MeetingIn, request: Request,
                   change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MEETING)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.create_meeting(db, s, data, cu, client_ip(request), change_req_id)
    return _out(db, s, cu, change_req_id)


@router.put("/meetings/{meeting_id}", summary="تعديل اجتماع مفتوح")
def update_meeting(scenario_id: UUID, meeting_id: UUID, data: MeetingUpdate, request: Request,
                   change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MEETING)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.update_meeting(db, s, meeting_id, data, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/meetings/{meeting_id}/close", summary="إغلاق الاجتماع واعتماد محضره (يقفل السجل)")
def close_meeting(scenario_id: UUID, meeting_id: UUID, data: MeetingClose, request: Request,
                  change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MEETING)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.close_meeting(db, s, meeting_id, data, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/meetings/{meeting_id}/reopen", summary="إعادة فتح اجتماع مغلق للتصحيح (2.1.0)")
def reopen_meeting(scenario_id: UUID, meeting_id: UUID, data: ArchiveIn, request: Request,
                   change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MEETING)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.reopen_meeting(db, s, meeting_id, data.version, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/meetings/{meeting_id}/archive", summary="حذف (أرشفة) اجتماع مفتوح")
def archive_meeting(scenario_id: UUID, meeting_id: UUID, data: ArchiveIn, request: Request,
                    change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MEETING)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.archive_meeting(db, s, meeting_id, data.version, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.put("/plan", summary="حفظ خطة المشروع (المنهجية والملاحظات)")
def save_plan(scenario_id: UUID, data: PlanIn, request: Request,
              change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.save_plan(db, s, data, cu, client_ip(request), change_req_id)
    return _out(db, s, cu, change_req_id)


@router.post("/plan/phases", status_code=201, summary="إضافة مرحلة للخطة")
def add_phase(scenario_id: UUID, data: PhaseIn, request: Request,
              change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.add_phase(db, s, data, cu, client_ip(request), change_req_id)
    return _out(db, s, cu, change_req_id)


@router.put("/plan/phases/{phase_id}", summary="تعديل مرحلة")
def update_phase(scenario_id: UUID, phase_id: UUID, data: PhaseUpdate, request: Request,
                 change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.update_phase(db, s, phase_id, data, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/plan/phases/{phase_id}/archive", summary="حذف (أرشفة) مرحلة لم تختبر")
def archive_phase(scenario_id: UUID, phase_id: UUID, data: ArchiveIn, request: Request,
                  change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.archive_phase(db, s, phase_id, data.version, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/plan/phases/{phase_id}/test", summary="تسجيل نتيجة اختبار المرحلة")
def test_phase(scenario_id: UUID, phase_id: UUID, data: PhaseTestIn, request: Request,
               change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission("phases.test")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.test_phase(db, s, phase_id, data, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/plan/phases/{phase_id}/test/clear", summary="مسح نتيجة اختبار المرحلة (2.1.0)")
def clear_phase_test(scenario_id: UUID, phase_id: UUID, data: ArchiveIn, request: Request,
                     change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission("phases.test")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.clear_phase_test(db, s, phase_id, data.version, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)


@router.post("/handover", status_code=201, summary="تسليم السيناريو للقسم المعني (ينقله إلى في الخدمة)")
def handover(scenario_id: UUID, data: HandoverIn, request: Request,
             change_req_id: UUID | None = CR, cu: CurrentUser = Depends(require_permission(*MANAGE)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.handover(db, s, data, cu, client_ip(request))
    return _out(db, s, cu, change_req_id)
