"""Protected attachment storage.

Files are written under <storage_dir>/uploads/YYYY/MM/<uuid>.<ext> (outside the web root) and are
served only through the API after a session and permission check. Type is validated by extension
AND file signature; size is limited while streaming. Large source files / VR builds are not
accepted: their approved storage location is recorded in the technical tab instead.
"""
import hashlib
import os
import uuid
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, Forbidden
from app.models.base import utcnow
from app.models.organization import ReferenceData
from app.models.scenario import Attachment, Scenario
from app.security.deps import CurrentUser
from app.services import access, audit

OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP = b"PK\x03\x04"

# extension -> (content type, signature check)
ALLOWED: dict[str, tuple[str, object]] = {
    "pdf": ("application/pdf", lambda h: h.startswith(b"%PDF-")),
    "png": ("image/png", lambda h: h.startswith(b"\x89PNG\r\n\x1a\n")),
    "jpg": ("image/jpeg", lambda h: h.startswith(b"\xff\xd8\xff")),
    "jpeg": ("image/jpeg", lambda h: h.startswith(b"\xff\xd8\xff")),
    "webp": ("image/webp", lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP"),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", lambda h: h.startswith(ZIP)),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", lambda h: h.startswith(ZIP)),
    "pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", lambda h: h.startswith(ZIP)),
    "doc": ("application/msword", lambda h: h.startswith(OLE)),
    "xls": ("application/vnd.ms-excel", lambda h: h.startswith(OLE)),
    "ppt": ("application/vnd.ms-powerpoint", lambda h: h.startswith(OLE)),
    "txt": ("text/plain; charset=utf-8", None),
    "csv": ("text/csv; charset=utf-8", None),
}
IMAGE_EXT = {"png", "jpg", "jpeg", "webp"}  # never SVG (it can carry script)
STORYBOARD_MAX_MB = 5  # security review A4
CHUNK = 1024 * 1024


def uploads_root() -> str:
    return os.path.join(get_settings().storage_dir, "uploads")


def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _clean_name(filename: str) -> str:
    name = os.path.basename((filename or "").replace("\\", "/")).strip()
    name = "".join(ch for ch in name if ch.isprintable() and ch not in '<>:"/\\|?*')
    return (name or "file")[:255]


def _is_text(sample: bytes) -> bool:
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError as e:
        # A multi-byte character may be cut at the sample boundary.
        return e.start >= len(sample) - 4


async def save_upload(db: Session, s: Scenario, file: UploadFile, document_type_id, description: str | None,
                      is_cover: bool, cu: CurrentUser, ip: str | None, purpose: str = "card") -> Attachment:
    access.ensure_view(cu, s)
    if not cu.has("documents.upload"):
        raise Forbidden("ليست لديك صلاحية إرفاق الوثائق.")
    if s.archived_at is not None:
        raise Forbidden("لا يمكن الإرفاق بسيناريو مؤرشف.")
    # 2.0.0-b2: minutes / test evidence of the development process are process records, outside the
    # approved-card lock (they do not change the card's documented data).
    from app.services.development import can_upload_for_development
    from app.services.srs import can_upload_storyboard
    board = purpose == "storyboard"  # 2.0.0-b3: storyboard scene images (process record, like development)
    dev = purpose == "development" or board
    if purpose == "development" and not can_upload_for_development(cu, s):
        raise Forbidden("ليست لديك صلاحية إرفاق وثائق التطوير لهذا السيناريو في مرحلته الحالية.")
    if board and not can_upload_storyboard(cu, s):
        raise Forbidden("ليست لديك صلاحية إضافة صور المخطط القصصي لهذا السيناريو في مرحلته الحالية.")
    if is_cover and dev:
        raise AppError("لا تضاف الصورة التعريفية من تبويب التطوير.", code="cover_type", status_code=422)
    if s.data_status == "approved" and not dev:
        raise Forbidden("البطاقة معتمدة. يلزم إعادة فتحها قبل إضافة مرفقات.")
    original = _clean_name(file.filename)
    ext = _ext(original)
    if board and ext not in IMAGE_EXT:
        raise AppError("صورة المشهد يجب أن تكون PNG أو JPG أو WEBP.", code="image_type", status_code=422)
    if ext not in ALLOWED:
        raise AppError("نوع الملف غير مسموح. الأنواع المسموحة: " + "، ".join(sorted(ALLOWED)), code="file_type",
                       status_code=422)
    if is_cover and ext not in IMAGE_EXT:
        raise AppError("الصورة التعريفية يجب أن تكون صورة (PNG أو JPG أو WEBP).", code="cover_type", status_code=422)
    if document_type_id is not None:
        dt = db.get(ReferenceData, document_type_id)
        if dt is None or dt.category != "document_type" or not dt.is_active:
            raise AppError("تصنيف الوثيقة غير صحيح.", code="invalid_reference", status_code=422)
    content_type, check = ALLOWED[ext]
    max_mb = min(get_settings().upload_max_mb, STORYBOARD_MAX_MB) if board else get_settings().upload_max_mb
    max_bytes = max_mb * 1024 * 1024

    now = datetime.now(timezone.utc)
    rel_dir = f"{now:%Y}/{now:%m}"
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    abs_dir = os.path.join(uploads_root(), rel_dir)
    os.makedirs(abs_dir, exist_ok=True)
    abs_path = os.path.join(abs_dir, stored_name)

    sha = hashlib.sha256()
    size = 0
    head = b""
    try:
        with open(abs_path, "xb") as out:
            while True:
                chunk = await file.read(CHUNK)
                if not chunk:
                    break
                if len(head) < 4096:
                    head += chunk[: 4096 - len(head)]
                size += len(chunk)
                if size > max_bytes:
                    raise AppError(f"حجم الملف يتجاوز الحد المسموح ({max_mb} ميجابايت).",
                                   code="file_too_large", status_code=413)
                sha.update(chunk)
                out.write(chunk)
        if size == 0:
            raise AppError("الملف فارغ.", code="empty_file", status_code=422)
        valid = _is_text(head) if check is None else check(head)
        if not valid:
            raise AppError("محتوى الملف لا يطابق نوعه.", code="file_signature", status_code=422)
        if board:  # security review A3: drop EXIF / XMP / text metadata without re-encoding
            from app.services.image_meta import strip_metadata
            with open(abs_path, "rb") as f:
                raw = f.read()
            try:
                clean = strip_metadata(ext, raw)
            except (ValueError, IndexError, KeyError):
                raise AppError("تعذر قراءة الصورة. احفظها من جديد بصيغة PNG أو JPG وأعد رفعها.",
                               code="file_signature", status_code=422) from None
            with open(abs_path, "wb") as f:
                f.write(clean)
            sha, size = hashlib.sha256(clean), len(clean)
    except BaseException:
        if os.path.exists(abs_path):
            os.remove(abs_path)
        raise

    a = Attachment(
        scenario_id=s.id, document_type_id=document_type_id, original_name=original,
        stored_path=f"{rel_dir}/{stored_name}", content_type=content_type, extension=ext, size_bytes=size,
        sha256=sha.hexdigest(), description=(description or None) and description[:500], is_cover=is_cover,
        created_by=cu.id, updated_by=cu.id,
    )
    db.add(a)
    db.flush()
    if not dev:
        from app.services.workflow import mark_section_activity
        mark_section_activity(db, s, "basic" if is_cover else "attachments", cu)
    audit.record(db, "upload", user=cu.user, ip=ip, entity_type="attachment", entity_id=a.id,
                 entity_label=f"{s.reference_no} – {original}",
                 changes={"file": original, "size_bytes": size, "type": ext, "cover": is_cover, "sha256": a.sha256,
                          **({"purpose": purpose} if dev else {}), **({"metadata_stripped": True} if board else {})})
    db.commit()
    return a


def file_path(a: Attachment) -> str:
    root = os.path.realpath(uploads_root())
    path = os.path.realpath(os.path.join(root, a.stored_path))
    if not path.startswith(root + os.sep):  # defence in depth against path manipulation
        raise Forbidden("مسار غير صالح.")
    return path


def archive_attachment(db: Session, s: Scenario, a: Attachment, cu: CurrentUser, ip: str | None) -> None:
    access.ensure_view(cu, s)
    if not (cu.has("scenarios.edit") or (cu.has("documents.upload") and a.created_by == cu.id)):
        raise Forbidden("يمكن حذف المرفق من رافعه أو من يملك صلاحية تعديل السيناريو.")
    if s.data_status == "approved" or s.archived_at is not None:
        raise Forbidden("لا يمكن حذف مرفق من بطاقة معتمدة أو مؤرشفة.")
    from app.services.development import attachment_locked
    if attachment_locked(db, a.id):
        raise Forbidden("المرفق دليل لاجتماع مغلق أو اختبار مرحلة أو محضر تسليم، ولا يمكن حذفه.",
                        code="attachment_locked")
    from app.services.srs import attachment_in_storyboard
    if attachment_in_storyboard(db, a.id):
        raise Forbidden("المرفق صورة في المخطط القصصي أو جزء من وثيقة متطلبات معتمدة، ولا يمكن حذفه.",
                        code="attachment_locked")
    a.archived_at, a.archived_by, a.updated_by = utcnow(), cu.id, cu.id
    audit.record(db, "archive", user=cu.user, ip=ip, entity_type="attachment", entity_id=a.id,
                 entity_label=f"{s.reference_no} – {a.original_name}")
    db.commit()
