"""2.0.0-b3: requirements document (SRS) versions, approval, export, and the storyboard editor.

Every route checks a permission first (require_permission), then the user's right to see THAT scenario
(programmers: assigned cards only), then the fine-grained rule in services/srs.py.
"""
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.scenario import Scenario
from app.schemas.development import ArchiveIn
from app.schemas.srs import DossierIn, SrsApprove, SrsCreate, SrsDocSettingsIn, SrsUpdate, StoryboardIn
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access, audit, dossier_export
from app.services import srs as svc
from app.services import srs_template
from app.services.srs_export import build_docx, file_name

router = APIRouter(prefix="/scenarios/{scenario_id}", tags=["وثيقة المتطلبات والمخطط القصصي"])
VIEW = ("scenarios.view_all", "scenarios.view_assigned")
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _get(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


@router.get("/srs", summary="وثيقة المتطلبات: الإصدارات والمخطط القصصي")
def get_srs(scenario_id: UUID, change_req_id: UUID | None = Query(None), cu: CurrentUser = Depends(require_permission(*VIEW)), db: Session = Depends(get_db)):
    return svc.payload(db, _get(db, cu, scenario_id), cu, change_req_id)


@router.post("/srs", status_code=201, summary="إنشاء إصدار جديد (مسودة) من وثيقة المتطلبات")
def create_srs(scenario_id: UUID, data: SrsCreate, request: Request,
               change_req_id: UUID | None = Query(None), cu: CurrentUser = Depends(require_permission("srs.edit")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    d = svc.create_version(db, s, data, cu, client_ip(request), change_req_id)
    return {**svc.payload(db, s, cu, change_req_id), "created_id": str(d.id)}


@router.get("/srs/{srs_id}", summary="محتوى إصدار من وثيقة المتطلبات")
def get_version(scenario_id: UUID, srs_id: UUID, cu: CurrentUser = Depends(require_permission(*VIEW)),
                db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    return svc.detail(db, s, svc.get_doc(db, s, srs_id))


@router.put("/srs/{srs_id}", summary="حفظ مسودة (يرفض للإصدار المعتمد)")
def update_version(scenario_id: UUID, srs_id: UUID, data: SrsUpdate, request: Request,
                   change_req_id: UUID | None = Query(None), cu: CurrentUser = Depends(require_permission("srs.edit")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.update_version(db, s, srs_id, data, cu, client_ip(request))
    return svc.detail(db, s, svc.get_doc(db, s, srs_id))


@router.post("/srs/{srs_id}/approve", summary="اعتماد إصدار بعد اجتماع اعتماد المتطلبات (يقفله)")
def approve(scenario_id: UUID, srs_id: UUID, data: SrsApprove, request: Request,
            change_req_id: UUID | None = Query(None), cu: CurrentUser = Depends(require_permission("srs.approve")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.approve(db, s, srs_id, data, cu, client_ip(request))
    return svc.payload(db, s, cu, change_req_id)


@router.post("/srs/{srs_id}/unapprove", summary="إلغاء اعتماد الإصدار (يعود مسودة) (2.1.0)")
def unapprove(scenario_id: UUID, srs_id: UUID, data: ArchiveIn, request: Request,
              change_req_id: UUID | None = Query(None), cu: CurrentUser = Depends(require_permission("srs.approve")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.unapprove(db, s, srs_id, data.version, cu, client_ip(request))
    return svc.payload(db, s, cu, change_req_id)


@router.get("/srs/{srs_id}/export", summary="تصدير الإصدار إلى Word")
def export(scenario_id: UUID, srs_id: UUID, request: Request, format: str = Query("docx", pattern="^docx$"),
           cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    d = svc.get_doc(db, s, srs_id)
    info = svc.detail(db, s, d)
    content = build_docx(db, info)
    svc.log_output(db, s, d, format, cu, client_ip(request))
    return Response(content, media_type=DOCX, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(file_name(info))}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.post("/dossier/export", summary="تصدير ملف السيناريو الكامل إلى Word (2.1.0)")
def export_dossier(scenario_id: UUID, data: DossierIn, request: Request,
                   cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    srs_info = None
    if data.srs_id is not None:
        srs_info = svc.detail(db, s, svc.get_doc(db, s, data.srs_id))
    tpl = svc._template_info(db, s)
    card = svc._card_info(db, s)
    from app.services.pipeline import STAGE_AR
    from app.services.srs_export import _month
    from datetime import date
    sc = {"reference_no": s.reference_no, "name_ar": s.name_ar, "name_en": s.name_en}
    rows = [("رقم السيناريو", s.reference_no),
            ("نوع السجل", "طلب تصميم" if s.origin == "request" else "سيناريو قائم (حصر)"),
            ("المرحلة الحالية", STAGE_AR.get(s.lifecycle_stage, s.lifecycle_stage or "—")),
            ("الجهة الطالبة", card["requesting_entity"] or "—"),
            ("التقنية والجهاز", " · ".join(x for x in (card["technology"], card["headset"]) if x) or "—")]
    study = data.kind == "study"
    content = dossier_export.build(db, scenario=sc, tpl=tpl, cover_rows=rows,
                                   parts=[p.model_dump() for p in data.parts], srs_info=None if study else srs_info,
                                   month=_month(date.today().isoformat()),
                                   **({"tag": "وثيقة دراسة طلب السيناريو", "subtitle": "SCENARIO REQUEST STUDY", "toc": False}
                                      if study else {}))
    audit.record(db, "export", user=cu.user, ip=client_ip(request), entity_type="scenario", entity_id=s.id,
                 entity_label=f"{s.reference_no} – {s.name_ar}",
                 note="تصدير وثيقة الدراسة (Word)" if study else "تصدير ملف السيناريو الكامل (Word)")
    db.commit()
    fname = dossier_export.file_name(sc, "Study") if study else dossier_export.file_name(sc)
    return Response(content, media_type=DOCX, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@router.post("/dossier/print-log", summary="تسجيل طباعة ملف السيناريو الكامل")
def dossier_print_log(scenario_id: UUID, request: Request,
                      cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    audit.record(db, "export", user=cu.user, ip=client_ip(request), entity_type="scenario", entity_id=s.id,
                 entity_label=f"{s.reference_no} – {s.name_ar}", note="طباعة ملف السيناريو الكامل")
    db.commit()
    return {"ok": True}


@router.post("/srs/{srs_id}/print-log", summary="تسجيل طباعة الإصدار أو حفظه PDF")
def print_log(scenario_id: UUID, srs_id: UUID, request: Request,
              cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.log_output(db, s, svc.get_doc(db, s, srs_id), "print", cu, client_ip(request))
    return {"ok": True}


@router.put("/storyboard", summary="حفظ المخطط القصصي (المشاهد مع الصور والتفاعلات ونقاط القرار)")
def save_storyboard(scenario_id: UUID, data: StoryboardIn, request: Request,
                    change_req_id: UUID | None = Query(None), cu: CurrentUser = Depends(require_permission("srs.edit")), db: Session = Depends(get_db)):
    s = _get(db, cu, scenario_id)
    svc.save_storyboard(db, s, data, cu, client_ip(request), change_req_id)
    return svc.payload(db, s, cu, change_req_id)


# ------------------------------------------------------------------ 2.1.0: cover / approval page texts (settings)
settings_router = APIRouter(tags=["وثيقة المتطلبات والمخطط القصصي"])


@settings_router.get("/settings/srs-document", summary="نصوص غلاف وثيقة المتطلبات وصفحة الاعتماد")
def get_doc_settings(cu: CurrentUser = Depends(require_permission("settings.manage")), db: Session = Depends(get_db)):
    return srs_template.public_info(db)


@settings_router.put("/settings/srs-document", summary="حفظ نصوص غلاف وثيقة المتطلبات وصفحة الاعتماد")
def save_doc_settings(data: SrsDocSettingsIn, request: Request,
                      cu: CurrentUser = Depends(require_permission("settings.manage")), db: Session = Depends(get_db)):
    srs_template.save_doc_settings(db, data.model_dump(exclude_unset=True), cu, client_ip(request))
    return srs_template.public_info(db)
