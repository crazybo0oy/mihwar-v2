"""Phase 6: the rules live in the database itself, not only in the API (a direct SQL write is refused too)."""
import pytest
from pydantic import ValidationError
from sqlalchemy import CheckConstraint, inspect, text
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.database import get_engine
from app.models import Base


def test_every_constraint_declared_in_the_models_exists_in_the_database():
    insp = inspect(get_engine())
    missing = []
    for t in Base.metadata.sorted_tables:
        db_checks = {c["name"] for c in insp.get_check_constraints(t.name)}
        db_fks = {(tuple(f["constrained_columns"]), f["referred_table"]) for f in insp.get_foreign_keys(t.name)}
        for c in t.constraints:
            if isinstance(c, CheckConstraint) and c.name and c.name not in db_checks:
                missing.append((t.name, c.name))
        for fk in t.foreign_key_constraints:
            if (tuple(fk.column_keys), fk.referred_table.name) not in db_fks:
                missing.append((t.name, fk.column_keys))
        for name in (n for n in [*db_checks, *(i["name"] for i in insp.get_indexes(t.name))] if n):
            assert len(name) <= 63, name  # PostgreSQL limit; Oracle 12.2+ allows 128 (docs/ORACLE_MIGRATION.md)
    assert missing == []


def _sql_fails(sql: str, **params):
    with pytest.raises(IntegrityError):
        with get_engine().begin() as conn:
            conn.execute(text(sql), params)


def test_direct_sql_violations_are_refused(admin):
    sid = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو القيود"}).json()["id"]
    uid = admin.get("/api/auth/me").json()["id"]
    # period end before start
    _sql_fails("INSERT INTO scenario_usage_records (id, scenario_id, record_type, period_start, period_end, version, "
               "created_at, updated_at) VALUES (gen_random_uuid(), :s, 'monthly', '2026-02-01', '2026-01-01', 1, now(), now())",
               s=sid)
    # unknown record type
    _sql_fails("INSERT INTO scenario_usage_records (id, scenario_id, record_type, period_start, period_end, version, "
               "created_at, updated_at) VALUES (gen_random_uuid(), :s, 'weekly', '2026-01-01', '2026-01-31', 1, now(), now())",
               s=sid)
    # usage record for a scenario that does not exist
    _sql_fails("INSERT INTO scenario_usage_records (id, scenario_id, record_type, period_start, period_end, version, "
               "created_at, updated_at) VALUES (gen_random_uuid(), gen_random_uuid(), 'monthly', '2026-01-01', '2026-01-31', 1, now(), now())")
    # duplicate user name and duplicate scenario reference number
    other = admin.post("/api/users", json={"username": "second.user", "full_name": "مستخدم ثان",
                                           "password": "User-Pass-2026", "role_codes": ["viewer"]}).json()["id"]
    _sql_fails("UPDATE users SET username = 'admin' WHERE id = :o", o=other)
    assert other != uid
    sid2 = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو ثان للقيود"}).json()["id"]
    _sql_fails("UPDATE scenarios SET reference_no = (SELECT reference_no FROM scenarios WHERE id = :a) WHERE id = :b",
               a=sid, b=sid2)
    # a scenario that has data cannot be physically deleted (no cascades: logical archive only)
    r = admin.post(f"/api/scenarios/{sid}/usage-records", json={
        "record_type": "monthly", "period_start": "2026-01-01", "period_end": "2026-01-31", "sessions_count": 2})
    assert r.status_code == 201, r.text
    _sql_fails("DELETE FROM scenarios WHERE id = :s", s=sid)


def _settings(**over):
    base = dict(environment="production", database_url="postgresql+psycopg://mihwar:Strong-DB-9x!q@db/mihwar",
                secret_key="kq3P9xZr2Lm8Vt6Wb4Ny7Hc1Jd5Fg0Se", cookie_secure=True, initial_admin_password="")
    base.update(over)
    return Settings(_env_file=None, **base)


def test_production_refuses_example_secrets_and_insecure_cookies():
    assert _settings().is_production  # a safe configuration is accepted
    for bad in (dict(secret_key="change-me-at-least-32-random-characters"),
                dict(secret_key="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                dict(database_url="postgresql+psycopg://mihwar:change-me-long-random-value@db/mihwar"),
                dict(cookie_secure=False),
                dict(initial_admin_password="Temp-Start-2026")):
        with pytest.raises(ValidationError, match="Unsafe production configuration"):
            _settings(**bad)
    # development keeps working with the example file so the local install is not blocked
    assert not _settings(environment="development", cookie_secure=False,
                         secret_key="change-me-at-least-32-random-characters").is_production
