"""Permanent deletion of whole scenario records (2.1.0, system administrator only).

MIHWAR is the owner's personal register, and the owner asked for a real delete next to archiving. A delete
removes the scenario and every row that depends on it (all tabs, lists, stages, meetings, SRS/TNA documents,
evaluations, change requests, attachments ...) in one transaction, then the stored attachment files. The
rows to remove are found from the foreign keys in the model, so a new table that references a scenario is
covered without changing this file. The audit log keeps a line for every deleted scenario.

Used by the "delete permanently" button on the card and by "undo import" (scenarios an import created).
"""
import os
import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Base
from app.models.scenario import Attachment, Scenario
from app.security.deps import CurrentUser
from app.services import attachments, audit


def _collect(db: Session, scenario_ids: list[uuid.UUID]) -> dict:
    """table name -> {referenced column name -> set of values} for every row that hangs off the scenarios."""
    found: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    found["scenarios"]["id"] = set(scenario_ids)
    rows: dict[str, list] = defaultdict(list)  # table -> list of (column, values) conditions
    changed = True
    while changed:  # repeat until no new dependent rows appear (covers any depth)
        changed = False
        for t in Base.metadata.sorted_tables:
            if t.name == "scenarios":
                continue
            for fk in t.foreign_keys:
                target = fk.column.table.name
                vals = found.get(target, {}).get(fk.column.name)
                if not vals:
                    continue
                needed = {c.column.name for other in Base.metadata.sorted_tables for c in other.foreign_keys
                          if c.column.table is t} | {c.name for c in t.primary_key.columns}
                for r in db.execute(select(t).where(fk.parent.in_(vals))).mappings():
                    key = tuple(r[c.name] for c in t.primary_key.columns)
                    if key in {k for k, _ in rows[t.name]}:
                        continue
                    rows[t.name].append((key, dict(r)))
                    for col in needed:
                        if r[col] is not None and r[col] not in found[t.name][col]:
                            found[t.name][col].add(r[col])
                    changed = True
    return rows


def delete_scenarios(db: Session, scenario_ids: list, cu: CurrentUser, ip: str | None, note: str) -> int:
    ids = [uuid.UUID(str(i)) for i in scenario_ids]
    scen = list(db.scalars(select(Scenario).where(Scenario.id.in_(ids))))
    if not scen:
        return 0
    ids = [s.id for s in scen]
    rows = _collect(db, ids)
    files = [attachments.file_path(a) for a in db.scalars(
        select(Attachment).where(Attachment.id.in_([k[0] for k, _ in rows.get("attachments", [])])))] \
        if rows.get("attachments") else []
    rows["scenarios"] = [((s.id,), {"id": s.id}) for s in scen]
    order = [t for t in Base.metadata.sorted_tables if t.name in rows]
    # Break reference cycles first: nullable references between rows that are all going away are cleared.
    for t in order:
        for fk in t.foreign_keys:
            if fk.parent.nullable and fk.column.table.name in rows:
                pk = list(t.primary_key.columns)
                for key, _ in rows[t.name]:
                    db.execute(t.update().where(*[c == v for c, v in zip(pk, key)]).values({fk.parent.name: None}))
    for t in reversed(order):
        pk = list(t.primary_key.columns)
        for key, _ in rows[t.name]:
            db.execute(t.delete().where(*[c == v for c, v in zip(pk, key)]))
    for s in scen:
        audit.record(db, "delete", user=cu.user, ip=ip, entity_type="scenario", entity_id=s.id,
                     entity_label=f"{s.reference_no} – {s.name_ar}", note=note)
    db.commit()
    for p in files:
        try:
            os.remove(p)
        except OSError:
            pass
    return len(scen)
