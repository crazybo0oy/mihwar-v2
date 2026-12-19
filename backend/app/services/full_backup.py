"""Full backup and restore from inside the system (2.1.0, system administrator only).

One ZIP holds everything needed to move MIHWAR to another PC:
- every table as CSV (same format as the migration export), INCLUDING password hashes so the same
  accounts sign in after the restore; session tokens and login attempts are never included;
- the stored files: uploads (attachments), branding (logo) and templates (Word template).

Restore replaces ALL data with the backup's in one transaction, then writes the files. It only accepts a
backup made by the same database version (schema revision), so an old file never meets a newer schema.
Before anything is changed, the current data is saved to <storage_dir>/safety-backups (last 3 kept), so a
wrong file can be undone by restoring that copy.
"""
import json
import os
import platform
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION, get_settings
from app.core.errors import AppError
from app.models.base import Base
from app.models.system import AuditLog
from app.security.deps import CurrentUser
from app.services import audit, data_export, data_load

FILE_DIRS = ("uploads", "branding", "templates")
SAFETY_DIR = "safety-backups"
SAFETY_KEEP = 3
MAX_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB


def _storage() -> Path:
    return Path(get_settings().storage_dir)


def _revision(db: Session) -> str | None:
    try:
        return db.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:  # noqa: BLE001
        db.rollback()
        return None


# 2.1.0 "حالة البيانات" (owner's request 2026-12-19): readings to tell which PC holds the newer data before a
# backup is moved from one PC to another.
COUNTED = [("scenarios", "السيناريوهات"), ("srs_documents", "وثائق SRS"), ("tna_documents", "وثائق الاحتياج التدريبي"),
           ("attachments", "المرفقات"), ("scenario_meetings", "الاجتماعات"), ("users", "المستخدمون"),
           ("audit_logs", "سجلات التدقيق")]
_NOT_ENTRY = {"login", "logout", "login_failed", "login_blocked", "restart", "export", "unlock"}


def _dir_size(path: Path) -> int:
    total = 0
    if path.is_dir():
        for p in path.rglob("*"):
            if p.is_file() and not p.is_symlink():
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
    return total


def status(db: Session) -> dict:
    """Last data entry, record counts, sizes, last backup, PC name and version of this installation."""
    last = db.scalars(select(AuditLog).where(AuditLog.succeeded.is_(True), AuditLog.action.notin_(_NOT_ENTRY),
                                             ~AuditLog.action.like("%export"))
                      .order_by(AuditLog.occurred_at.desc()).limit(1)).first()
    backup = db.scalars(select(AuditLog).where(AuditLog.entity_type == "full_backup", AuditLog.action == "export",
                                               AuditLog.succeeded.is_(True))
                        .order_by(AuditLog.occurred_at.desc()).limit(1)).first()
    counts = []
    for table, label in COUNTED:
        try:
            n = db.scalar(text(f'SELECT count(*) FROM "{table}"'))  # table names are constants above
        except Exception:  # noqa: BLE001
            db.rollback()
            n = None
        counts.append({"table": table, "label": label, "count": n})
    try:
        db_bytes = db.scalar(text("SELECT pg_database_size(current_database())"))
    except Exception:  # noqa: BLE001
        db.rollback()
        db_bytes = None
    root = _storage()
    return {
        "device": platform.node() or None,
        "app_version": APP_VERSION,
        "schema_revision": _revision(db),
        "last_entry": {"at": last.occurred_at.isoformat(), "user": last.username, "action": last.action,
                       "what": last.entity_label} if last else None,
        "last_backup_at": backup.occurred_at.isoformat() if backup else None,
        "counts": counts,
        "db_bytes": db_bytes,
        "files_bytes": sum(_dir_size(root / d) for d in FILE_DIRS),
    }


def write_backup(db: Session, target) -> dict:
    """Write the full backup ZIP to a path or binary file object; returns the manifest."""
    root = _storage()
    files = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        manifest = data_export.write_tables(db, z, keep_passwords=True, kind="backup")
        for d in FILE_DIRS:
            base = root / d
            if not base.is_dir():
                continue
            for p in sorted(base.rglob("*")):
                if p.is_file() and not p.is_symlink():
                    z.write(p, "files/" + p.relative_to(root).as_posix())
                    files += 1
        summary = status(db)
        summary["generated_at_utc"] = manifest.get("generated_at_utc")
        z.writestr("summary.json", json.dumps(summary, ensure_ascii=False, indent=1).encode("utf-8"))
        z.writestr("README.txt", (
            "نسخة احتياطية كاملة من نظام محور: كل البيانات والمرفقات والشعار.\n"
            "لاستعادتها في جهاز آخر: ثبّت محور بنفس الإصدار، ثم الإعدادات ← النسخ الاحتياطي ← استيراد نسخة.\n"
            "الملف يحتوي على كل بيانات النظام وبصمات كلمات المرور: احفظه في مكان آمن.\n").encode("utf-8"))
    manifest["files"] = files
    return manifest


def backup_name() -> str:
    return f"mihwar-backup-{datetime.now().strftime('%Y%m%d-%H%M')}.zip"


def create_download(db: Session, cu: CurrentUser, ip: str | None) -> tuple[str, str]:
    """Build the backup in a temporary file (the caller streams and deletes it)."""
    fd, path = tempfile.mkstemp(prefix="mihwar-backup-", suffix=".zip")
    os.close(fd)
    try:
        manifest = write_backup(db, path)
    except Exception:
        os.unlink(path)
        raise
    total = sum(t["rows"] for t in manifest["tables"].values())
    audit.record(db, "export", user=cu.user, entity_type="full_backup", entity_label="تنزيل نسخة احتياطية كاملة",
                 ip=ip, note=f"{total} سجل، {manifest['files']} ملف")
    db.commit()
    return path, backup_name()


def _check(db: Session, z: zipfile.ZipFile) -> dict:
    try:
        manifest = json.loads(z.read("manifest.json"))
    except (KeyError, ValueError):
        raise AppError("الملف ليس نسخة احتياطية من محور.", code="backup_invalid")
    if manifest.get("system") != "MIHWAR" or manifest.get("kind") != "backup":
        raise AppError("الملف ليس نسخة احتياطية كاملة من محور. استخدم ملفًا نزّلته من زر \"تنزيل نسخة كاملة\".",
                       code="backup_invalid")
    current = _revision(db)
    if manifest.get("schema_revision") != current:
        raise AppError(
            f"النسخة من إصدار مختلف لقاعدة البيانات ({manifest.get('schema_revision')}) والنظام الحالي ({current}). "
            "حدّث النظام في الجهازين لنفس الإصدار ثم أعد المحاولة.", code="backup_version")
    known = set(Base.metadata.tables)
    for name in manifest.get("load_order", []):
        if name not in known or f"data/{name}.csv" not in z.namelist():
            raise AppError("النسخة ناقصة أو تالفة.", code="backup_invalid")
    bad = z.testzip()
    if bad:
        raise AppError(f"النسخة تالفة (الملف {bad}).", code="backup_invalid")
    return manifest


def _safe_targets(z: zipfile.ZipFile) -> list[tuple[zipfile.ZipInfo, Path]]:
    root = _storage().resolve()
    out = []
    for info in z.infolist():
        if not info.filename.startswith("files/") or info.is_dir():
            continue
        rel = info.filename[len("files/"):]
        if rel.split("/", 1)[0] not in FILE_DIRS:
            continue
        dest = (root / rel).resolve()
        if root not in dest.parents:
            raise AppError("النسخة تحتوي على مسار ملف غير مسموح.", code="backup_invalid")
        out.append((info, dest))
    return out


def _save_safety_copy(db: Session) -> str:
    d = _storage() / SAFETY_DIR
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"mihwar-before-restore-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    write_backup(db, str(path))
    old = sorted(d.glob("mihwar-before-restore-*.zip"), reverse=True)[SAFETY_KEEP:]
    for p in old:
        p.unlink(missing_ok=True)
    return path.name


def _newer(a: str | None, b: str | None) -> str:
    if not a and not b:
        return "unknown"
    if not a:
        return "backup"
    if not b:
        return "current"
    a_t, b_t = datetime.fromisoformat(a), datetime.fromisoformat(b)
    return "same" if a_t == b_t else ("current" if a_t > b_t else "backup")


def inspect(db: Session, upload_path: str) -> dict:
    """Compare a backup file with this PC before importing it (nothing is changed)."""
    try:
        z = zipfile.ZipFile(upload_path)
    except zipfile.BadZipFile:
        raise AppError("الملف ليس نسخة احتياطية من محور.", code="backup_invalid")
    with z:
        try:
            manifest = json.loads(z.read("manifest.json"))
        except (KeyError, ValueError):
            raise AppError("الملف ليس نسخة احتياطية من محور.", code="backup_invalid")
        if manifest.get("system") != "MIHWAR" or manifest.get("kind") != "backup":
            raise AppError("الملف ليس نسخة احتياطية كاملة من محور.", code="backup_invalid")
        try:
            summary = json.loads(z.read("summary.json"))
        except (KeyError, ValueError):  # backups made before 2.1.0 "حالة البيانات": counts from the manifest
            summary = {"last_entry": None, "device": None, "db_bytes": None, "files_bytes": None}
        tables = manifest.get("tables", {})
        summary["counts"] = [{"table": t, "label": lbl, "count": (tables.get(t) or {}).get("rows")} for t, lbl in COUNTED]
        summary["generated_at_utc"] = manifest.get("generated_at_utc")
        summary["schema_revision"] = manifest.get("schema_revision")
        summary["app_version"] = manifest.get("app_version")
        summary["file_bytes_zip"] = os.path.getsize(upload_path)
    current = status(db)
    same_schema = summary.get("schema_revision") == current["schema_revision"]
    return {"backup": summary, "current": current, "compatible": same_schema,
            "newer": _newer((current["last_entry"] or {}).get("at"), (summary.get("last_entry") or {}).get("at"))}


def restore(db: Session, upload_path: str, cu: CurrentUser, ip: str | None) -> dict:
    try:
        z = zipfile.ZipFile(upload_path)
    except zipfile.BadZipFile:
        raise AppError("الملف ليس نسخة احتياطية من محور.", code="backup_invalid")
    with z:
        manifest = _check(db, z)
        targets = _safe_targets(z)
        safety = _save_safety_copy(db)
        username = cu.user.username
        try:
            # One TRUNCATE of every table (names from the model, never from the file): it is transactional in
            # PostgreSQL and ignores the users <-> departments reference cycle that row deletes would trip on.
            names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
            db.execute(text(f"TRUNCATE {names}"))
            result = data_load.load_zip(db, z, allow_non_empty=True, keep_passwords=True, commit=False)
            audit.record(db, "restore", username=username, entity_type="full_backup",
                         entity_label="استيراد نسخة احتياطية كاملة", ip=ip,
                         note=f"نسخة {manifest.get('generated_at_utc', '')[:16]}؛ نسخة الأمان قبل الاستيراد: {safety}")
            db.commit()
        except AppError:
            db.rollback()
            raise
        except Exception as e:  # noqa: BLE001
            db.rollback()
            raise AppError(f"تعذر استيراد النسخة، ولم يتغير شيء في البيانات: {e}", code="backup_failed")
        for info, dest in targets:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
    return {"tables": result["tables"], "rows": result["rows"], "files": len(targets), "safety_copy": safety,
            "backup_time": manifest.get("generated_at_utc")}
