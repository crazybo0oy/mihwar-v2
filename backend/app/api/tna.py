"""2.1.0: training needs analysis (TNA) document: versions, approval, Word export, print log."""
from datetime import date
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.scenario import Scenario
from app.schemas.srs import TnaApprove, TnaCreate, TnaUpdate
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access, dossier_export
from app.services import tna as svc

router = APIRouter(prefix="/scenarios/{scenario_id}/tna", tags=["وثيقة الاحتياج التدريبي"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _get(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


@router.get("", summary="وثيقة الاحتياج التدريبي: الإصدارات والصلاحيات")
def get_tna(scenario_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.payload(db, _get(db, cu, scenario_id), cu)


@router.post("", status_code=201, summary="إنشاء إصدار جديد (مسودة) معبأ من البطاقة")
def create_tna(scenario_id: UUID, data: TnaCreate, request: Request,
               cu: CurrentUser = Depends(require_permission(svc.EDIT_PERM)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    d = svc.create_version(db, s, data, cu, client_ip(request))
    return svc.detail(db, s, d)


@router.get("/{tna_id}", summary="محتوى إصدار من وثيقة الاحتياج التدريبي")
def get_version(scenario_id: UUID, tna_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return svc.detail(db, s, svc.get_doc(db, s, tna_id))


@router.put("/{tna_id}", summary="حفظ المسودة (يرفض للإصدار المعتمد)")
def update_version(scenario_id: UUID, tna_id: UUID, data: TnaUpdate, request: Request,
                   cu: CurrentUser = Depends(require_permission(svc.EDIT_PERM)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.update_version(db, s, tna_id, data, cu, client_ip(request))
    return svc.detail(db, s, svc.get_doc(db, s, tna_id))


@router.post("/{tna_id}/approve", summary="اعتماد الإصدار مع اسم ممثل الجهة الطالبة (يقفله)")
def approve(scenario_id: UUID, tna_id: UUID, data: TnaApprove, request: Request,
            cu: CurrentUser = Depends(require_permission(svc.APPROVE_PERM)), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.approve(db, s, tna_id, data, cu, client_ip(request))
    return svc.payload(db, s, cu)


@router.get("/{tna_id}/export", summary="تصدير الإصدار إلى Word بالقالب المعتمد")
def export(scenario_id: UUID, tna_id: UUID, request: Request,
           cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    from app.services.srs_export import _month
    s = _get(db, cu, scenario_id)
    d = svc.get_doc(db, s, tna_id)
    info = svc.detail(db, s, d)
    sc = info["scenario"]
    rows = [("رقم السيناريو", s.reference_no), ("الإصدار", str(d.version_no)),
            ("الحالة", dossier_export.TNA_STATUS.get(d.status, d.status)),
            ("الجهة الطالبة", info["card"]["requesting_entity"] or "—")]
    content = dossier_export.build(db, scenario=sc, tpl=info["template"], cover_rows=rows,
                                   parts=dossier_export.tna_parts(info), srs_info=None,
                                   month=_month(date.today().isoformat()), tag="وثيقة تحليل الاحتياج التدريبي",
                                   subtitle="TRAINING NEEDS ANALYSIS", toc=False)
    svc.log_output(db, s, d, "docx", cu, client_ip(request))
    return Response(content, media_type=DOCX, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(dossier_export.file_name(sc, 'TNA'))}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.post("/{tna_id}/print-log", summary="تسجيل طباعة الإصدار أو حفظه PDF")
def print_log(scenario_id: UUID, tna_id: UUID, request: Request,
              cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.log_output(db, s, svc.get_doc(db, s, tna_id), "print", cu, client_ip(request))
    return {"ok": True}
