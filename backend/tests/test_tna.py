"""2.1.0: training needs analysis (TNA) document: prefill from the card, versions, immutable approval,
separation of duties, SRS objectives from the approved TNA, Word export, permissions, migration 0013."""
import io
import os

from alembic import command
from alembic.config import Config
from docx import Document
from sqlalchemy import inspect

from app.core.database import get_engine
from tests.test_lifecycle import act, card, new_request, requesting_entity, set_sod  # noqa: F401

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tna(c, sid):
    r = c.get(f"/api/scenarios/{sid}/tna")
    assert r.status_code == 200, r.text
    return r.json()


def create(c, sid, expect=201, **body):
    r = c.post(f"/api/scenarios/{sid}/tna", json=body)
    assert r.status_code == expect, r.text
    return r.json()


def fill(c, sid, d, **bodies):
    secs = [{"section_code": x["section_code"], "body": bodies.get(x["section_code"], f"نص {x['title']}")}
            for x in d["sections"]]
    r = c.put(f"/api/scenarios/{sid}/tna/{d['id']}", json={"version": d["version"], "sections": secs})
    assert r.status_code == 200, r.text
    return r.json()


def test_tna_prefill_versions_approval_and_lock(admin, requesting_entity):  # noqa: F811
    sid = new_request(admin)
    p = tna(admin, sid)
    assert p["available"] and p["can"]["create"] and p["status"]["exists"] is False
    d = create(admin, sid)
    codes = [x["section_code"] for x in d["sections"]]
    assert len(codes) == 14 and codes[0] == "problem" and codes[11] == "vr_fit" and codes[-1] == "recommendation"
    assert "الجهة الطالبة التجريبية" in d["sections"][6]["body"]  # target group prefilled from the card
    assert d["sections"][-1]["is_default"]  # guidance text, not counted as filled
    create(admin, sid, expect=409)  # one open draft only

    d = fill(admin, sid, d, objectives="1. يتقن المتدرب التدرج في استخدام القوة")
    assert tna(admin, sid)["status"]["filled"] == 14

    set_sod(admin, "warn")
    r = admin.post(f"/api/scenarios/{sid}/tna/{d['id']}/approve", json={"version": d["version"], "entity_approver": "ممثل الجهة"})
    assert r.status_code == 409 and "self_approval_reason_required" in r.text
    r = admin.post(f"/api/scenarios/{sid}/tna/{d['id']}/approve",
                   json={"version": d["version"], "entity_approver": "النقيب أحمد – ممثل الجهة", "self_approval_reason": "المختص الوحيد"})
    assert r.status_code == 200, r.text
    v1 = r.json()["versions"][0]
    assert v1["status"] == "approved" and v1["self_approved"] and len(v1["content_sha256"]) == 64

    # approved = locked for everyone
    d1 = admin.get(f"/api/scenarios/{sid}/tna/{d['id']}").json()
    r = admin.put(f"/api/scenarios/{sid}/tna/{d['id']}", json={"version": d1["version"], "sections": []})
    assert r.status_code == 409 and "tna_locked" in r.text

    # new version copies the approved text; approving it supersedes v1
    d2 = create(admin, sid, change_summary="تحديث العدد")
    assert d2["version_no"] == 2 and d2["sections"][12]["body"].startswith("1. يتقن")
    d2 = fill(admin, sid, d2, objectives="1. هدف معدل")
    r = admin.post(f"/api/scenarios/{sid}/tna/{d2['id']}/approve",
                   json={"version": d2["version"], "entity_approver": "ممثل الجهة", "self_approval_reason": "المختص الوحيد"})
    assert [v["status"] for v in r.json()["versions"]] == ["approved", "superseded"]

    # Word export with the approved cover
    r = admin.get(f"/api/scenarios/{sid}/tna/{d2['id']}/export")
    assert r.status_code == 200 and "TNA" in r.headers["content-disposition"]
    doc = Document(io.BytesIO(r.content))
    text = "\n".join([p.text for p in doc.paragraphs] + [c.text for t in doc.tables for row in t.rows for c in row.cells])
    assert "تحليل الاحتياج التدريبي" in text and "هدف معدل" in text and "الإصدارات والاعتماد" in text


def test_tna_objectives_prefill_srs_and_permissions(admin, make_user, requesting_entity):  # noqa: F811
    from app.core.database import get_session_factory
    from app.models.scenario import Scenario
    from app.services.srs import prefill
    sid = new_request(admin)
    d = create(admin, sid)
    d = fill(admin, sid, d, objectives="1. هدف من وثيقة الاحتياج")
    set_sod(admin, "off")
    r = admin.post(f"/api/scenarios/{sid}/tna/{d['id']}/approve", json={"version": d["version"], "entity_approver": "ممثل الجهة"})
    assert r.status_code == 200, r.text
    with get_session_factory()() as db:
        import uuid
        assert prefill(db, db.get(Scenario, uuid.UUID(sid)), "learning_objectives") == "1. هدف من وثيقة الاحتياج"

    viewer = make_user("tna_viewer", ["viewer"])
    assert tna(viewer, sid)["can"] == {"create": False, "edit": False, "approve": False, "export": False} or \
        tna(viewer, sid)["can"]["create"] is False
    assert viewer.post(f"/api/scenarios/{sid}/tna", json={}).status_code == 403

    # rejected request: closed
    sid2 = new_request(admin, name="طلب سيرفض")
    act(admin, sid2, "start_study")
    act(admin, sid2, "reject", reason="خارج النطاق")
    assert tna(admin, sid2)["can"]["create"] is False
    create(admin, sid2, expect=409)


def test_migration_0013_up_and_down(admin):
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    try:
        command.downgrade(cfg, "0012")
        assert "tna_documents" not in inspect(eng).get_table_names()
        command.upgrade(cfg, "head")
        assert {"tna_documents", "tna_sections"} <= set(inspect(eng).get_table_names())
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()


def test_flexible_personal_use_tna_and_study_document(admin, requesting_entity):  # noqa: F811
    """2.1.0 (personal use): TNA approval needs neither complete sections nor an entity name; the study document
    exports to Word; the technical opinion lands in the study tab."""
    set_sod(admin, "off")
    sid = new_request(admin)
    d = create(admin, sid)
    r = admin.post(f"/api/scenarios/{sid}/tna/{d['id']}/approve", json={"version": d["version"]})
    assert r.status_code == 200, r.text
    v = admin.get(f"/api/scenarios/{sid}").json()["lifecycle"]["request"]["version"]
    r = admin.put(f"/api/scenarios/{sid}/request", json={"version": v, "tech_tools": "Unity", "tech_approach": "إعادة استخدام",
                                                         "tech_attendees": "أحمد", "tech_requirements": "Quest 3"})
    assert r.status_code == 200 and r.json()["lifecycle"]["request"]["tech_tools"] == "Unity"
    r = admin.post(f"/api/scenarios/{sid}/dossier/export", json={"kind": "study", "parts": [
        {"title": "الجدوى والرأي الفني", "blocks": [{"t": "kv", "rows": [["البرامج والأدوات", "Unity"]]}]}]})
    assert r.status_code == 200 and "Study" in r.headers["content-disposition"], r.text
    doc = Document(io.BytesIO(r.content))
    text = "\n".join([p.text for p in doc.paragraphs] + [c.text for t in doc.tables for row in t.rows for c in row.cells])
    assert "وثيقة دراسة طلب السيناريو" in text and "Unity" in text
