"""2.1.0: permanent delete of a whole scenario record and undo of an import (administrator only)."""
from tests.test_lifecycle import requesting_entity  # noqa: F401
import os

from tests.test_insights import make_xlsx, new_scenario, save_technical

PDF = b"%PDF-1.4\n%test\n"


def test_delete_scenario_permanently_with_everything(admin, make_user, db):
    from app.models.scenario import Attachment
    from app.services import attachments
    keep = new_scenario(admin, "سيناريو يبقى")
    s = new_scenario(admin, "سيناريو للحذف النهائي")
    sid = s["id"]
    save_technical(admin, sid, has_source_files=True)
    card = admin.get(f"/api/scenarios/{sid}").json()
    r = admin.put(f"/api/scenarios/{sid}/training", json={"version": card["sections"]["training"]["version"],
                  "training_need": "حاجة", "objectives": [{"objective_text": "هدف"}], "skills": [], "courses": []})
    assert r.status_code == 200, r.text
    r = admin.post(f"/api/scenarios/{sid}/attachments", files={"file": ("دليل.pdf", PDF, "application/pdf")})
    assert r.status_code == 201, r.text
    path = attachments.file_path(db.get(Attachment, __import__("uuid").UUID(r.json()["id"])))
    assert os.path.exists(path)
    admin.post(f"/api/scenarios/{sid}/tna", json={})  # a document hanging off the scenario, if allowed

    head = make_user("head-x", ["section_head"])
    assert head.post(f"/api/scenarios/{sid}/delete", json={"confirm_reference_no": s["reference_no"]}).status_code == 403
    bad = admin.post(f"/api/scenarios/{sid}/delete", json={"confirm_reference_no": "XX-1"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "confirm_mismatch"
    r = admin.post(f"/api/scenarios/{sid}/delete", json={"confirm_reference_no": s["reference_no"].lower()})
    assert r.status_code == 200, r.text
    assert admin.get(f"/api/scenarios/{sid}").status_code == 404
    assert not os.path.exists(path)
    assert admin.get(f"/api/scenarios/{keep['id']}").status_code == 200
    log = admin.get("/api/audit-logs", params={"action": "delete", "entity_type": "scenario"}).json()["items"]
    assert any(s["reference_no"] in x["entity_label"] for x in log)


def test_undo_import_deletes_created_scenarios_only(admin):
    from app.services.importer import COLUMNS
    keys = [k for k, *_ in COLUMNS]
    old = new_scenario(admin, "سيناريو قديم")
    content = make_xlsx([[{"name_ar": n}.get(k, "") for k in keys] for n in ("مستورد أ", "مستورد ب")]
                        + [[{"name_ar": "سيناريو قديم", "keywords": "من الملف"}.get(k, "") for k in keys]])
    b = admin.post("/api/data/imports", files={"file": ("u.xlsx", content, "application/octet-stream")}).json()
    d = admin.post(f"/api/data/imports/{b['id']}/commit", json={"version": b["version"]}).json()
    assert d["result"]["imported"] == 2 and d["result"]["updated"] == 1
    r = admin.post(f"/api/data/imports/{b['id']}/undo")
    assert r.status_code == 200 and r.json()["deleted"] == 2
    assert admin.get("/api/scenarios", params={"q": "مستورد"}).json()["total"] == 0
    assert admin.get(f"/api/scenarios/{old['id']}").status_code == 200
    assert all(x["id"] != b["id"] for x in admin.get("/api/data/imports").json()["items"])


def test_delete_request_with_documents_and_history(admin, requesting_entity):  # noqa: F811
    from tests.test_tna import act, create, fill, new_request, set_sod
    sid = new_request(admin)
    act(admin, sid, "start_study")
    d = create(admin, sid)
    d = fill(admin, sid, d, objectives="هدف")
    set_sod(admin, "off")
    assert admin.post(f"/api/scenarios/{sid}/tna/{d['id']}/approve", json={"version": d["version"]}).status_code == 200
    act(admin, sid, "approve")
    act(admin, sid, "advance")
    r = admin.post(f"/api/scenarios/{sid}/srs", json={})
    assert r.status_code == 201, r.text
    ref = admin.get(f"/api/scenarios/{sid}").json()["reference_no"]
    r = admin.post(f"/api/scenarios/{sid}/delete", json={"confirm_reference_no": ref})
    assert r.status_code == 200, r.text
    assert admin.get(f"/api/scenarios/{sid}").status_code == 404
