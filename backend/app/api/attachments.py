"""Attachments: upload, protected download, document library."""
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFound
from app.models.identity import User
from app.models.organization import ReferenceData
from app.models.scenario import Attachment, Scenario
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import access
from app.services import attachments as svc
from app.services.scenarios import normalize

router = APIRouter(tags=["الوثائق والمرفقات"])


def _out(a: Attachment, doc_type: str | None = None, uploader: str | None = None, scenario: Scenario | None = None):
    d = {"id": str(a.id), "scenario_id": str(a.scenario_id), "original_name": a.original_name,
         "extension": a.extension, "content_type": a.content_type, "size_bytes": a.size_bytes,
         "document_type_id": str(a.document_type_id) if a.document_type_id else None, "document_type": doc_type,
         "description": a.description, "is_cover": a.is_cover, "sha256": a.sha256,
         "created_at": a.created_at.isoformat(), "created_by": str(a.created_by) if a.created_by else None,
         "uploaded_by": uploader}
    if scenario is not None:
        d["scenario_reference_no"] = scenario.reference_no
        d["scenario_name"] = scenario.name_ar
    return d


def _scenario(db: Session, cu: CurrentUser, scenario_id: UUID) -> Scenario:
    s = db.get(Scenario, scenario_id)
    access.ensure_view(cu, s)
    return s


def _base_query():
    return (select(Attachment, ReferenceData.name_ar, User.full_name, Scenario)
            .join(Scenario, Scenario.id == Attachment.scenario_id)
            .outerjoin(ReferenceData, ReferenceData.id == Attachment.document_type_id)
            .outerjoin(User, User.id == Attachment.created_by)
            .where(Attachment.archived_at.is_(None)))


@router.get("/scenarios/{scenario_id}/attachments", summary="مرفقات السيناريو")
def list_for_scenario(scenario_id: UUID, cu: CurrentUser = Depends(require_permission("documents.view")),
                      db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    rows = db.execute(_base_query().where(Attachment.scenario_id == s.id).order_by(Attachment.created_at.desc())).all()
    return [_out(a, dt, up) for a, dt, up, _ in rows]


@router.post("/scenarios/{scenario_id}/attachments", status_code=201, summary="رفع مرفق")
async def upload(scenario_id: UUID, request: Request, file: UploadFile = File(...),
                 document_type_id: UUID | None = Form(None), description: str | None = Form(None, max_length=500),
                 is_cover: bool = Form(False), purpose: str = Form("card", pattern="^(card|development|storyboard)$"),
                 cu: CurrentUser = Depends(require_permission("documents.upload")), db: Session = Depends(get_db)):
    s = _scenario(db, cu, scenario_id)
    a = await svc.save_upload(db, s, file, document_type_id, description, is_cover, cu, client_ip(request),
                              purpose=purpose)
    return _out(a)


def _attachment(db: Session, cu: CurrentUser, attachment_id: UUID) -> tuple[Attachment, Scenario]:
    a = db.get(Attachment, attachment_id)
    if a is None or a.archived_at is not None:
        raise NotFound("المرفق غير موجود.")
    s = db.get(Scenario, a.scenario_id)
    try:
        access.ensure_view(cu, s)
    except NotFound:
        raise NotFound("المرفق غير موجود.") from None
    return a, s


@router.get("/attachments/{attachment_id}/download", summary="تنزيل مرفق")
def download(attachment_id: UUID, inline: bool = False,
             cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    a, _ = _attachment(db, cu, attachment_id)
    path = svc.file_path(a)
    disp = "inline" if inline and a.extension in svc.IMAGE_EXT else "attachment"
    return FileResponse(path, media_type=a.content_type, headers={
        "Content-Disposition": f"{disp}; filename*=UTF-8''{quote(a.original_name)}",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Cache-Control": "private, no-store",
    })


@router.post("/attachments/{attachment_id}/archive", summary="حذف (أرشفة) مرفق")
def archive(attachment_id: UUID, request: Request,
            cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    a, s = _attachment(db, cu, attachment_id)
    svc.archive_attachment(db, s, a, cu, client_ip(request))
    return {"ok": True}


@router.get("/documents", summary="مكتبة الوثائق")
def library(q: str | None = Query(None, max_length=200), document_type_id: UUID | None = None,
            extension: str | None = Query(None, max_length=10), page: int = Query(1, ge=1),
            page_size: int = Query(20, ge=1, le=100),
            cu: CurrentUser = Depends(require_permission("documents.view")), db: Session = Depends(get_db)):
    qy = _base_query().where(Scenario.archived_at.is_(None), access.visibility_filter(cu))
    if document_type_id:
        qy = qy.where(Attachment.document_type_id == document_type_id)
    if extension:
        qy = qy.where(Attachment.extension == extension.lower())
    if q:
        for term in normalize(q).split()[:6]:
            qy = qy.where(or_(func.lower(Attachment.original_name).like(f"%{term}%"),
                              func.lower(func.coalesce(Attachment.description, "")).like(f"%{term}%"),
                              Scenario.search_text.like(f"%{term}%"),
                              func.lower(Scenario.reference_no).like(f"%{term}%")))
    total = db.scalar(select(func.count()).select_from(qy.order_by(None).subquery())) or 0
    rows = db.execute(qy.order_by(Attachment.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_out(a, dt, up, s) for a, dt, up, s in rows], "total": total, "page": page,
            "page_size": page_size}
