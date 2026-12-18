"""Load a full export (ZIP from /api/data/export) into an EMPTY database that already has the MIHWAR schema.

This is the reference loader for migration (to a new PostgreSQL server or, after creating the schema
there, to Oracle Database – see docs/ORACLE_MIGRATION.md). It:
- reads tables in the manifest's load_order;
- converts each CSV value to the column type (UUID, dates in UTC, 1/0 booleans, decimals, NULL for empty);
- inserts references that point forward (self references and the users <-> departments cycle) as NULL
  first and fills them in a second pass, so no foreign key is ever violated;
- gives every user an unusable password hash (passwords are never exported) and forces a change:
  administrators set new passwords with `python -m app.cli reset-password <user>`.
"""
import csv
import io
import json
import uuid
import zipfile
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, Uuid, func, select, update
from sqlalchemy.orm import Session

from app.models import Base

MIGRATED_PASSWORD = "!migrated-password-reset-required"
KEEP_EMPTY = {"alembic_version"}


def _convert(col, raw: str):
    if raw == "":
        return None
    t = col.type
    if isinstance(t, Uuid):
        return uuid.UUID(raw)
    if isinstance(t, Boolean):
        return raw in ("1", "true", "True")
    if isinstance(t, DateTime):
        return datetime.fromisoformat(raw)
    if isinstance(t, Date):
        return date.fromisoformat(raw)
    if isinstance(t, Integer):
        return int(raw)
    if isinstance(t, Numeric):
        return Decimal(raw)
    return raw


def load_zip(db: Session, content, *, allow_non_empty: bool = False, keep_passwords: bool = False,
             commit: bool = True) -> dict:
    """content: the ZIP bytes, or an open zipfile.ZipFile. keep_passwords=True (full backup restore) keeps
    the exported password hashes and does not force a password change; commit=False leaves the
    transaction to the caller."""
    z = content if isinstance(content, zipfile.ZipFile) else zipfile.ZipFile(io.BytesIO(content))
    manifest = json.loads(z.read("manifest.json"))
    tables = Base.metadata.tables
    if not allow_non_empty:
        for name in manifest["load_order"]:
            if name in tables and db.scalar(select(func.count()).select_from(tables[name])):
                raise RuntimeError(f"Target table {name} is not empty; load into an empty database only.")
    loaded: set[str] = set()
    deferred: list[tuple] = []  # (table, pk values, column, value)
    counts = {}
    for name in manifest["load_order"]:
        t = tables.get(name)
        if t is None:
            raise RuntimeError(f"Unknown table in export: {name}")
        rows = list(csv.DictReader(io.StringIO(z.read(f"data/{name}.csv").decode("utf-8-sig"))))
        forward = {fk.parent.name for fk in t.foreign_keys
                   if fk.column.table.name == name or fk.column.table.name not in loaded}
        pk = [c.name for c in t.primary_key.columns]
        batch = []
        for r in rows:
            values = {}
            for c in t.columns:
                if c.name in r:
                    values[c.name] = _convert(c, r[c.name])
                elif name == "users" and c.name == "password_hash":
                    values[c.name] = MIGRATED_PASSWORD
            if name == "users" and not keep_passwords:
                values["must_change_password"] = True
            for col in forward:
                if values.get(col) is not None:
                    deferred.append((t, {k: values[k] for k in pk}, col, values[col]))
                    values[col] = None
            batch.append(values)
        if batch:
            db.execute(t.insert(), batch)
        loaded.add(name)
        counts[name] = len(batch)
    for t, key, col, val in deferred:
        cond = [t.c[k] == v for k, v in key.items()]
        keep = {c.name: c for c in t.columns if c.onupdate is not None}  # e.g. updated_at: keep the exported value
        db.execute(update(t).where(*cond).values({col: val, **keep}))
    expected = {n: info["rows"] for n, info in manifest["tables"].items()}
    if counts != expected:
        raise RuntimeError(f"Row counts differ from the manifest: {counts} vs {expected}")
    if commit:
        db.commit()
    return {"tables": len(counts), "rows": sum(counts.values()), "deferred_references": len(deferred)}
