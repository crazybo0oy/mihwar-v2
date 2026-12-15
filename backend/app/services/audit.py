"""Audit trail writer. Secrets are stripped before anything is stored."""
import json
import re
from datetime import date, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.system import AuditLog

_SECRET_KEY_RE = re.compile(r"(password|passwd|secret|token|hash|api_key|apikey|credential)", re.I)


def _clean(value):
    if isinstance(value, dict):
        return {k: ("***" if _SECRET_KEY_RE.search(str(k)) else _clean(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_clean(v) for v in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    return value


def diff(before: dict, after: dict) -> dict:
    """Return {field: {"from": old, "to": new}} for changed fields only."""
    out = {}
    for k in sorted(set(before) | set(after)):
        if before.get(k) != after.get(k):
            out[k] = {"from": before.get(k), "to": after.get(k)}
    return out


def record(
    db: Session,
    action: str,
    *,
    user=None,
    username: str | None = None,
    entity_type: str | None = None,
    entity_id=None,
    entity_label: str | None = None,
    changes: dict | None = None,
    ip: str | None = None,
    succeeded: bool = True,
    note: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=getattr(user, "id", None),
        username=(username or getattr(user, "username", None)),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        entity_label=(entity_label or None) and entity_label[:200],
        changes=json.dumps(_clean(changes), ensure_ascii=False) if changes else None,
        ip_address=ip,
        succeeded=succeeded,
        note=(note or None) and note[:500],
    )
    db.add(entry)
    return entry
