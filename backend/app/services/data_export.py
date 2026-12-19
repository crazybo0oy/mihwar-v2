"""Full data export for migration (section 30): one CSV per table + manifest.json, zipped.

- Tables are written in foreign-key dependency order, so loading them in the manifest order into
  Oracle (or any database) never breaks a reference.
- Ids (UUID), reference numbers and all foreign keys are kept as they are.
- Secrets are never exported: password hashes, session tokens and login attempts are excluded.
- Dates/times are ISO 8601 in UTC; booleans are 1/0; empty cells are NULL.
"""
import csv
import io
import json
import zipfile
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import APP_VERSION
from app.models.base import Base, utcnow
from app.security.deps import CurrentUser
from app.services import audit

EXCLUDED_TABLES = {"user_sessions": "رموز الجلسات سرية", "login_attempts": "سجل أمني لا يرحّل"}
EXCLUDED_COLUMNS = {"users": {"password_hash"}}


def _val(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return format(v, "f")
    return str(v)


def build_zip(db: Session) -> tuple[bytes, dict]:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        manifest = write_tables(db, z)
        z.writestr("README.txt", (
            "تصدير كامل لبيانات نظام محور لأغراض الترحيل.\n"
            "حمّل الجداول بترتيب load_order في manifest.json للمحافظة على العلاقات.\n"
            "المعرفات UUID والأرقام المرجعية محفوظة كما هي. لا يتضمن الملف كلمات المرور أو رموز الجلسات.\n"
            "راجع docs/ORACLE_MIGRATION.md وdocs/DATA_DICTIONARY.md.\n").encode("utf-8"))
    return buf.getvalue(), manifest


def write_tables(db: Session, z: zipfile.ZipFile, *, keep_passwords: bool = False, kind: str = "export") -> dict:
    """Write one CSV per table and manifest.json into an open ZIP. keep_passwords=True is for the full
    backup only (restoring it on another PC must keep the sign-ins working)."""
    excluded_cols = {} if keep_passwords else EXCLUDED_COLUMNS
    tables = [t for t in Base.metadata.sorted_tables if t.name not in EXCLUDED_TABLES]
    try:
        revision = db.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:  # noqa: BLE001
        db.rollback()
        revision = None
    manifest = {"system": "MIHWAR", "app_version": APP_VERSION, "schema_revision": revision,
                "generated_at_utc": utcnow().isoformat(), "encoding": "UTF-8 (with BOM)",
                "null": "empty cell", "boolean": "1/0", "datetime": "ISO 8601, UTC",
                "kind": kind, "load_order": [], "tables": {},
                "excluded": {"tables": EXCLUDED_TABLES, "columns": {k: sorted(v) for k, v in excluded_cols.items()}}}
    for t in tables:
        cols = [c for c in t.columns if c.name not in excluded_cols.get(t.name, set())]
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow([c.name for c in cols])
        pk = list(t.primary_key.columns)
        n = 0
        for row in db.execute(select(*cols).order_by(*pk)):
            w.writerow([_val(v) for v in row])
            n += 1
        z.writestr(f"data/{t.name}.csv", out.getvalue().encode("utf-8-sig"))
        manifest["load_order"].append(t.name)
        manifest["tables"][t.name] = {
            "rows": n,
            "primary_key": [c.name for c in pk],
            "columns": [{"name": c.name, "type": str(c.type), "nullable": bool(c.nullable)} for c in cols],
            "foreign_keys": [{"column": fk.parent.name, "references": f"{fk.column.table.name}.{fk.column.name}"}
                             for fk in t.foreign_keys],
        }
    z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return manifest


def export_all(db: Session, cu: CurrentUser, ip: str | None) -> tuple[bytes, str]:
    data, manifest = build_zip(db)
    total = sum(t["rows"] for t in manifest["tables"].values())
    audit.record(db, "export", user=cu.user, entity_type="full_export", entity_label="تصدير جميع البيانات", ip=ip,
                 note=f"{len(manifest['tables'])} جدول، {total} سجل")
    db.commit()
    return data, f"mihwar-full-export-{datetime.now().strftime('%Y%m%d-%H%M')}.zip"
