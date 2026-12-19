"""2.0.0 batch 5: upgrade rehearsal from release 1.1.0 (architect review §4.1, "تغير أرقام المؤشرات").

1. Rebuild the test database with the 1.1.0 code itself (git commit of the 1.1.0 release, extracted to a temp
   folder): alembic upgrade to its head (0006), bootstrap, seed the demo data (20 scenarios, assignments,
   evaluations) and record the 14 KPI values computed by the 1.1.0 code.
2. Upgrade to the 2.0.0 head with the current code, bootstrap (adds the six process KPIs), recompute: the 14 values
   (numerator, denominator, value) must be identical.
3. Downgrade to 0006: the 1.1.0 code reads the same 14 values again; upgrade to head again: same values.

Skipped when git or the 1.1.0 commit is not available (e.g. an installation copied without .git).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.core.database import get_engine, get_session_factory
from app.models.identity import User
from app.security.deps import CurrentUser
from app.services import kpis
from app.services.bootstrap import bootstrap

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(BACKEND_DIR)
RELEASE_110 = "8876c3c"  # "Release 1.1.0: English interface with per-user language switch"
REGISTRY = ("inventory_completion", "data_completeness", "approved_share", "active_share", "course_linked",
            "measurable_objectives", "source_files", "technical_docs", "assessment_tools", "results_measured",
            "needs_development", "evaluated_share", "assignment_completion", "card_duration")

OLD_SCRIPT = r'''
import json, sys
from sqlalchemy import select
from app.core.database import get_session_factory
from app.models.identity import User
from app.security.deps import CurrentUser
from app.services import kpis
db = get_session_factory()()
if sys.argv[1] == "seed":
    from app.services.bootstrap import bootstrap
    from app.services.demo import seed_demo
    bootstrap(db)
    db.commit()
    seed_demo(db, password="Demo-Rehearsal-2026")
u = db.scalar(select(User).where(User.username == "admin"))
cu = CurrentUser(user=u, session=None, permissions={"scenarios.view_all", "assignments.view_all"})
print("KPIS=" + json.dumps({k: [None if x is None else float(x) for x in v] for k, v in kpis.compute_all(db, cu).items()}))
'''


def _old_tree():
    if not shutil.which("git"):
        pytest.skip("git is not available")
    if subprocess.run(["git", "-C", REPO, "cat-file", "-e", RELEASE_110 + "^{commit}"],
                      capture_output=True).returncode != 0:
        pytest.skip("the 1.1.0 release commit is not available in this checkout")
    tmp = tempfile.mkdtemp(prefix="mihwar-110-")
    archive = subprocess.run(["git", "-C", REPO, "archive", RELEASE_110, "backend"], capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
    return tmp, os.path.join(tmp, "backend")


def _run_old(old_backend, *args):
    env = {**os.environ, "PYTHONPATH": old_backend}
    r = subprocess.run([sys.executable, *args], cwd=old_backend, env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-4000:]
    return r.stdout


def _old_kpis(old_backend, mode):
    out = _run_old(old_backend, "-c", OLD_SCRIPT, mode)
    line = next(x for x in out.splitlines() if x.startswith("KPIS="))
    return _norm(json.loads(line[5:]))


def _norm(d):
    return {k: tuple(None if x is None else round(float(x), 6) for x in d[k]) for k in REGISTRY}


def _new_kpis():
    db = get_session_factory()()
    try:
        bootstrap(db)
        db.commit()
        u = db.scalar(select(User).where(User.username == "admin"))
        cu = CurrentUser(user=u, session=None, permissions={"scenarios.view_all", "assignments.view_all"})
        vals = kpis.compute_all(db, cu)
        codes = set(db.scalars(select(kpis.KpiDefinition.code)))
        return _norm(vals), vals, codes
    finally:
        db.close()


def test_upgrade_from_110_keeps_the_14_kpi_values():
    tmp, old_backend = _old_tree()
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    try:
        eng.dispose()
        command.downgrade(cfg, "base")
        # 1.1.0: schema 0006, bootstrap, demo data, KPI values from the 1.1.0 code
        _run_old(old_backend, "-m", "alembic", "upgrade", "head")
        before = _old_kpis(old_backend, "seed")
        assert sum(1 for v in before.values() if v[2] is not None) >= 10, before  # a meaningful baseline
        print("\n1.1.0 demo KPI values (numerator, denominator, value):", json.dumps(before, ensure_ascii=False))
        # 2.0.0: upgrade, bootstrap, same 14 values; the six process KPIs exist
        eng.dispose()
        command.upgrade(cfg, "head")
        after, raw, codes = _new_kpis()
        # 2.1.0 (owner's choice): one entity only, so the separate beneficiary field no longer counts in data
        # completeness; every other KPI value is unchanged
        changed = {"data_completeness"}
        assert {k: v for k, v in after.items() if k not in changed} == {k: v for k, v in before.items() if k not in changed}
        assert after["data_completeness"][2] is not None
        assert set(kpis.PROCESS_KPIS) <= codes and len(codes) == 20
        assert all(k in raw for k in kpis.PROCESS_KPIS)
        # downgrade to 1.1.0 and back: values unchanged both ways
        eng.dispose()
        command.downgrade(cfg, "0006")
        assert _old_kpis(old_backend, "read") == before
        eng.dispose()
        command.upgrade(cfg, "head")
        assert _new_kpis()[0] == after
    finally:
        eng.dispose()
        command.upgrade(cfg, "head")
        shutil.rmtree(tmp, ignore_errors=True)
