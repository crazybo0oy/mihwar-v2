"""Phase 6: a full export loads back into an empty database with the same ids, values and relations."""
import io
import zipfile

import pytest
from sqlalchemy import select, text

from app.core.database import get_engine
from app.models import Base
from app.models.identity import User
from app.security.passwords import hash_password
from app.services.data_load import MIGRATED_PASSWORD, load_zip
from app.services.demo import seed_demo


def _data_files(content: bytes) -> dict[str, bytes]:
    z = zipfile.ZipFile(io.BytesIO(content))
    return {n: z.read(n) for n in z.namelist() if n.startswith("data/")}


def test_export_then_load_into_empty_database_round_trip(admin, db, new_client):
    seed_demo(db, "Demo-Pass-2026x")  # demo users + 20 demo scenarios with sections, assignments ...
    db.commit()
    first = admin.get("/api/data/export")
    assert first.status_code == 200
    before = _data_files(first.content)

    # refuses a database that already holds data
    with pytest.raises(RuntimeError, match="not empty"):
        load_zip(db, first.content)
    db.rollback()

    tables = ", ".join(sorted(Base.metadata.tables))
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    result = load_zip(db, first.content)
    assert result["rows"] > 100 and result["deferred_references"] > 0

    # passwords were not exported: every user must get a new one
    users = db.scalars(select(User)).all()
    assert users and all(u.password_hash == MIGRATED_PASSWORD and u.must_change_password for u in users)
    c = new_client()
    c.login("admin", "Changed-Pass-2026", expect=401)
    adm = db.scalar(select(User).where(User.username == "admin"))
    adm.password_hash, adm.must_change_password = hash_password("Migrated-Pass-2026"), False
    db.commit()
    c.login("admin", "Migrated-Pass-2026")

    # a second export is identical table by table (same ids, values, references)
    second = c.get("/api/data/export")
    assert second.status_code == 200
    after = _data_files(second.content)
    assert set(after) == set(before)
    # rows that legitimately change: the admin's password timestamps, the new session's audit entry
    for name in before:
        if name in ("data/users.csv", "data/audit_logs.csv"):
            continue
        assert after[name] == before[name], name
    b_users = before["data/users.csv"].decode("utf-8-sig").splitlines()
    a_users = after["data/users.csv"].decode("utf-8-sig").splitlines()
    assert len(a_users) == len(b_users) and a_users[0] == b_users[0]
    # rows are exported in primary-key (random UUID) order, so the new session's entries can land
    # anywhere: every earlier audit row must still be there, unchanged
    b_audit = before["data/audit_logs.csv"].decode("utf-8-sig").splitlines()
    a_audit = set(after["data/audit_logs.csv"].decode("utf-8-sig").splitlines())
    assert b_audit[0] in a_audit and all(line in a_audit for line in b_audit)
