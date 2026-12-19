"""UI customisation, demo display mode, import and full export (phase 5)."""
import os
import tempfile
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, Forbidden, NotFound
from app.schemas.insights import DemoIn, IdentityIn, ImportRowIn, UiConfigIn, VersionIn
from app.schemas.scenarios import SodSettingIn
from app.security.catalog import ADMIN_ROLE
from app.security.deps import CurrentUser, require_permission
from app.security.sessions import client_ip
from app.services import customization as ui
from app.services import data_export, full_backup, importer

router = APIRouter(tags=["تخصيص الواجهة والاستيراد والتصدير"])


# ------------------------------------------------------------------ 2.0.0: separation of duties (request approval)
@router.get("/settings/workflow", summary="إعداد فصل المهام في اعتماد الطلبات")
def get_workflow_settings(cu: CurrentUser = Depends(require_permission("settings.manage")),
                          db: Session = Depends(get_db)):
    from app.services import lifecycle
    from app.services import pipeline
    from app.services import reminders
    return {"sod_request_approval": lifecycle.sod_mode(db), "modes": list(lifecycle.SOD_MODES),
            "decision_alert_days": pipeline.decision_alert_days(db), "reminders": reminders.describe(db)}


@router.put("/settings/workflow", summary="حفظ إعداد فصل المهام (off / warn / enforce)")
def save_workflow_settings(data: SodSettingIn, request: Request,
                           cu: CurrentUser = Depends(require_permission("settings.manage")),
                           db: Session = Depends(get_db)):
    from app.services import lifecycle, pipeline, reminders
    if data.reminders:  # 2.0.0 reminders: validated first (422 leaves nothing saved); committed below
        reminders.save(db, data.reminders, cu, client_ip(request))
    if data.decision_alert_days is not None:  # 2.0.0-b5; committed by set_sod_mode below
        pipeline.set_decision_alert_days(db, data.decision_alert_days, cu, client_ip(request))
    return {"sod_request_approval": lifecycle.set_sod_mode(db, data.mode, cu, client_ip(request)),
            "decision_alert_days": pipeline.decision_alert_days(db), "reminders": reminders.describe(db)}


# ------------------------------------------------------------------ public look (also used by the login page)
@router.get("/ui-config", summary="إعدادات المظهر العامة")
def ui_config(db: Session = Depends(get_db)):
    return ui.public_config(db)


@router.get("/branding/logo", summary="الشعار المعتمد")
def logo():
    p = ui.logo_path()
    if p is None:
        raise NotFound("لا يوجد شعار.")
    return FileResponse(p, media_type="image/png" if p.suffix == ".png" else "image/jpeg",
                        headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


# ------------------------------------------------------------------ customisation (settings.manage)
@router.get("/settings/ui", summary="إعدادات تخصيص الواجهة")
def get_ui(cu: CurrentUser = Depends(require_permission("settings.manage")), db: Session = Depends(get_db)):
    cfg, version = ui.get_ui(db)
    return {"config": cfg, "version": version, "defaults": ui.default_ui(), "fonts": ui.FONTS,
            "menu_ids": ui.MENU_IDS, "public": ui.public_config(db),
            "chart_types": {k: t for k, _, _, t in ui.CHARTS}}


@router.put("/settings/ui", summary="حفظ تخصيص الواجهة")
def save_ui(data: UiConfigIn, request: Request, cu: CurrentUser = Depends(require_permission("settings.manage")),
            db: Session = Depends(get_db)):
    ui.save_ui(db, data.config, data.version, cu, client_ip(request))
    cfg, version = ui.get_ui(db)
    return {"config": cfg, "version": version}


@router.post("/settings/ui/reset", summary="استعادة التصميم الافتراضي")
def reset_ui(request: Request, cu: CurrentUser = Depends(require_permission("settings.manage")),
             db: Session = Depends(get_db)):
    ui.reset_ui(db, cu, client_ip(request))
    cfg, version = ui.get_ui(db)
    return {"config": cfg, "version": version}


@router.put("/settings/identity", summary="اسم النظام والنصوص التعريفية")
def save_identity(data: IdentityIn, request: Request, cu: CurrentUser = Depends(require_permission("settings.manage")),
                  db: Session = Depends(get_db)):
    ui.save_identity(db, data.model_dump(exclude_unset=True), cu, client_ip(request))
    return ui.public_config(db)


@router.post("/settings/logo", summary="رفع شعار معتمد (PNG/JPG حتى 1 ميجابايت)")
async def upload_logo(request: Request, file: UploadFile = File(...),
                      cu: CurrentUser = Depends(require_permission("settings.manage")), db: Session = Depends(get_db)):
    content = await file.read(1024 * 1024 + 1)
    ui.save_logo(db, content, cu, client_ip(request))
    return {"has_logo": True}


@router.delete("/settings/logo", summary="إزالة الشعار")
def delete_logo(request: Request, cu: CurrentUser = Depends(require_permission("settings.manage")),
                db: Session = Depends(get_db)):
    ui.remove_logo(db, cu, client_ip(request))
    return {"has_logo": False}


# ------------------------------------------------------------------ demo display mode (demo.manage)
@router.get("/settings/demo-mode", summary="إعدادات وضع العرض التجريبي")
def get_demo(cu: CurrentUser = Depends(require_permission("demo.manage")), db: Session = Depends(get_db)):
    d, version = ui.get_demo(db)
    return {**d, "version": version, "cards_def": [{"key": k, "title": t} for k, t, _ in ui.CARDS],
            "charts_def": [{"key": k, "title": t} for k, t, _, _ in ui.CHARTS]}


@router.put("/settings/demo-mode", summary="حفظ وضع العرض التجريبي")
def save_demo(data: DemoIn, request: Request, cu: CurrentUser = Depends(require_permission("demo.manage")),
              db: Session = Depends(get_db)):
    ui.save_demo(db, data.model_dump(), data.version, cu, client_ip(request))
    d, version = ui.get_demo(db)
    return {**d, "version": version}


# ------------------------------------------------------------------ import (data.import)
@router.get("/data/import/template", summary="قالب Excel الموحد للاستيراد")
def import_template(cu: CurrentUser = Depends(require_permission("data.import")), db: Session = Depends(get_db)):
    return Response(importer.template(db),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote("mihwar-import-template.xlsx")})


@router.get("/data/imports", summary="سجل عمليات الاستيراد")
def import_list(cu: CurrentUser = Depends(require_permission("data.import")), db: Session = Depends(get_db)):
    return {"items": importer.list_batches(db)}


@router.post("/data/imports", status_code=201, summary="رفع ملف ومعاينته دون استيراد")
async def import_upload(request: Request, file: UploadFile = File(...),
                        cu: CurrentUser = Depends(require_permission("data.import")), db: Session = Depends(get_db)):
    content = await file.read(importer.MAX_BYTES + 1)
    b = importer.preview(db, content, file.filename or "", cu, client_ip(request))
    return importer.batch_out(db, b)


@router.get("/data/imports/{batch_id}", summary="معاينة عملية استيراد")
def import_get(batch_id: UUID, cu: CurrentUser = Depends(require_permission("data.import")),
               db: Session = Depends(get_db)):
    return importer.batch_out(db, importer.get_batch(db, batch_id))


@router.put("/data/imports/{batch_id}/rows/{row_no}", summary="تصحيح صف أو استبعاده")
def import_row(batch_id: UUID, row_no: int, data: ImportRowIn,
               cu: CurrentUser = Depends(require_permission("data.import")), db: Session = Depends(get_db)):
    b = importer.update_row(db, importer.get_batch(db, batch_id), row_no, data.values, data.skip, data.version, cu)
    return importer.batch_out(db, b)


@router.post("/data/imports/{batch_id}/commit", summary="تأكيد الاستيراد")
def import_commit(batch_id: UUID, data: VersionIn, request: Request,
                  cu: CurrentUser = Depends(require_permission("data.import")), db: Session = Depends(get_db)):
    b = importer.commit(db, importer.get_batch(db, batch_id), data.version, cu, client_ip(request))
    return importer.batch_out(db, b)


@router.post("/data/imports/{batch_id}/cancel", summary="إلغاء الاستيراد")
def import_cancel(batch_id: UUID, data: VersionIn, request: Request,
                  cu: CurrentUser = Depends(require_permission("data.import")), db: Session = Depends(get_db)):
    b = importer.cancel(db, importer.get_batch(db, batch_id), data.version, cu, client_ip(request))
    return importer.batch_out(db, b, with_rows=False)


@router.delete("/data/imports/{batch_id}", status_code=204, summary="حذف عملية من سجل الاستيراد (لا يمس السيناريوهات)")
def import_remove(batch_id: UUID, request: Request, cu: CurrentUser = Depends(require_permission("data.import")),
                  db: Session = Depends(get_db)):
    importer.remove(db, importer.get_batch(db, batch_id), cu, client_ip(request))
    return Response(status_code=204)


@router.post("/data/imports/{batch_id}/undo", summary="التراجع عن استيراد: حذف السيناريوهات التي أنشأها – مدير النظام")
def import_undo(batch_id: UUID, request: Request, cu: CurrentUser = Depends(require_permission("data.import")),
                db: Session = Depends(get_db)):
    if ADMIN_ROLE not in cu.role_codes:
        raise Forbidden("التراجع عن الاستيراد لمدير النظام فقط.")
    return {"deleted": importer.undo(db, importer.get_batch(db, batch_id), cu, client_ip(request))}


@router.get("/data/imports/{batch_id}/errors.csv", summary="تنزيل الصفوف الخاطئة والمكررة لتصحيحها")
def import_errors(batch_id: UUID, cu: CurrentUser = Depends(require_permission("data.import")),
                  db: Session = Depends(get_db)):
    b = importer.get_batch(db, batch_id)
    return Response(importer.errors_csv(b), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote("mihwar-import-errors.csv")})


# ------------------------------------------------------------------ full export (data.export)
@router.get("/data/export", summary="تصدير جميع البيانات بالمعرفات والعلاقات (ZIP من CSV)")
def full_export(request: Request, cu: CurrentUser = Depends(require_permission("data.export")),
                db: Session = Depends(get_db)):
    data, name = data_export.export_all(db, cu, client_ip(request))
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
                             "Cache-Control": "private, no-store"})


# ------------------------------------------------------------------ 2.1.0: full backup / restore (administrator)
def _admin(cu: CurrentUser = Depends(require_permission("data.export"))) -> CurrentUser:
    if ADMIN_ROLE not in cu.role_codes:
        raise Forbidden("النسخ الاحتياطي الكامل لمدير النظام فقط.")
    return cu


@router.get("/data/backup", summary="تنزيل نسخة احتياطية كاملة (البيانات والملفات) – مدير النظام")
def backup_download(request: Request, cu: CurrentUser = Depends(_admin), db: Session = Depends(get_db)):
    path, name = full_backup.create_download(db, cu, client_ip(request))
    return FileResponse(path, media_type="application/zip", background=BackgroundTask(os.unlink, path),
                        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
                                 "Cache-Control": "private, no-store"})


@router.get("/data/status", summary="حالة البيانات في هذا الجهاز: آخر إدخال والأعداد والحجم – مدير النظام")
def data_status(cu: CurrentUser = Depends(_admin), db: Session = Depends(get_db)):
    return full_backup.status(db)


async def _save_upload(file: UploadFile) -> str:
    fd, path = tempfile.mkstemp(prefix="mihwar-restore-", suffix=".zip")
    try:
        size = 0
        with os.fdopen(fd, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > full_backup.MAX_BYTES:
                    raise AppError("الملف أكبر من الحد المسموح (2 جيجابايت).", code="backup_too_large")
                out.write(chunk)
    except Exception:
        os.unlink(path)
        raise
    return path


@router.post("/data/backup/inspect", summary="مقارنة نسخة احتياطية ببيانات هذا الجهاز قبل استيرادها – مدير النظام")
async def backup_inspect(file: UploadFile = File(...), cu: CurrentUser = Depends(_admin), db: Session = Depends(get_db)):
    if not cu.has("data.import"):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")
    path = await _save_upload(file)
    try:
        return full_backup.inspect(db, path)
    finally:
        os.unlink(path)


@router.post("/data/backup/restore", summary="استيراد نسخة احتياطية كاملة تستبدل كل البيانات – مدير النظام")
async def backup_restore(request: Request, file: UploadFile = File(...), cu: CurrentUser = Depends(_admin),
                         db: Session = Depends(get_db)):
    if not cu.has("data.import"):
        raise Forbidden("ليست لديك صلاحية لتنفيذ هذا الإجراء.")
    fd, path = tempfile.mkstemp(prefix="mihwar-restore-", suffix=".zip")
    try:
        size = 0
        with os.fdopen(fd, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > full_backup.MAX_BYTES:
                    raise AppError("الملف أكبر من الحد المسموح (2 جيجابايت).", code="backup_too_large")
                out.write(chunk)
        return full_backup.restore(db, path, cu, client_ip(request))
    finally:
        os.unlink(path)
