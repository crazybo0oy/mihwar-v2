"""2.0.0 batch 3: requirements document (SRS) versions, immutability of approved versions, approval rules
(closed requirements-approval meeting with signed minutes), separation of duties, storyboard (stable scene ids,
image rules, metadata stripping, frozen snapshot), Word export, handover warning, permissions, migration 0009."""
import io
import json
import os
import struct
import zlib

from alembic import command
from alembic.config import Config
from docx import Document
from sqlalchemy import delete, select, text

from app.core.database import get_engine
from app.models.identity import Permission, Role, RolePermission
from app.services.bootstrap import bootstrap
from tests.test_development import (  # noqa: F401
    approved_request, close, department, dev, handover, meeting, mid_of, upload,
)
from tests.test_lifecycle import card, requesting_entity, set_sod  # noqa: F401

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRS_PERMS = {"srs.edit", "srs.approve"}


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def png(with_text=True) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\xff\x00\x00")
    meta = _chunk(b"tEXt", b"Author\x00Secret Person GPS 25.2,55.3") if with_text else b""
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + meta + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def jpeg_with_exif() -> bytes:
    exif = b"Exif\x00\x00GPS-LOCATION-SECRET"
    seg = lambda m, d: b"\xff" + bytes([m]) + struct.pack(">H", len(d) + 2) + d  # noqa: E731
    return (b"\xff\xd8" + seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00") + seg(0xE1, exif)
            + seg(0xDB, b"\x00" + bytes(64)) + seg(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"\x12\x34" + b"\xff\xd9")


def img(c, sid, name="scene.png", data=None, ctype="image/png", expect=201):
    r = c.post(f"/api/scenarios/{sid}/attachments", files={"file": (name, data or png(), ctype)},
               data={"purpose": "storyboard"})
    assert r.status_code == expect, r.text
    return r.json()


def srs(c, sid):
    r = c.get(f"/api/scenarios/{sid}/srs")
    assert r.status_code == 200, r.text
    return r.json()


def new_version(c, sid, expect=201, **body):
    r = c.post(f"/api/scenarios/{sid}/srs", json=body)
    assert r.status_code == expect, r.text
    return r.json()


def version(c, sid, vid):
    r = c.get(f"/api/scenarios/{sid}/srs/{vid}")
    assert r.status_code == 200, r.text
    return r.json()


def save(c, sid, v, bodies: dict, expect=200):
    r = c.put(f"/api/scenarios/{sid}/srs/{v['id']}", json={"version": v["version"], "sections": [
        {"section_code": k, "body": b} for k, b in bodies.items()]})
    assert r.status_code == expect, r.text
    return r.json()


def approve(c, sid, v, mtg, expect=200, **extra):
    r = c.post(f"/api/scenarios/{sid}/srs/{v['id']}/approve", json={"version": v["version"], "meeting_id": mtg, **extra})
    assert r.status_code == expect, r.text
    return r.json()


def req_meeting(c, sid):
    att = upload(c, sid, "محضر اعتماد.pdf")
    d = meeting(c, sid, "requirements_approval", entity_rep_name="ممثل الجهة", entity_rep_role="مدير الإدارة",
                minutes_att_id=att)
    m = mid_of(d, "requirements_approval")
    close(c, sid, m)
    return m["id"]


def storyboard(c, sid, scenes, expect=200):
    r = c.put(f"/api/scenarios/{sid}/storyboard", json={"version": srs(c, sid)["storyboard"]["version"],
                                                         "scenes": scenes})
    assert r.status_code == expect, r.text
    return r.json()


# ------------------------------------------------------------------ versions, prefill, immutability
def test_versions_prefill_approval_and_immutability(admin):
    sid = approved_request(admin)
    r = admin.put(f"/api/scenarios/{sid}/training", json={"version": 0, "objectives": [
        {"objective_text": "أن يطبق المتدرب إجراءات السلامة"}, {"objective_text": "أن يتخذ القرار المناسب"}]})
    assert r.status_code == 200, r.text
    d = srs(admin, sid)
    assert d["available"] and d["can"]["create"] and d["versions"] == []
    created = new_version(admin, sid, language="en")  # 2.1.0: English stays available per document
    v1 = version(admin, sid, created["created_id"])
    assert v1["language"] == "en" and v1["template"]["language"] == "en"
    codes = [x["section_code"] for x in v1["sections"]]
    assert codes[:3] == ["purpose", "learning_objectives", "scope"] and len(codes) == 19
    assert codes[-1] == "requirements_ar" and not {"introduction", "definitions", "technical"} & set(codes)
    obj = next(x for x in v1["sections"] if x["section_code"] == "learning_objectives")
    assert "1. أن يطبق المتدرب" in obj["body"] and "2. أن يتخذ" in obj["body"]
    assert "Client Department" in next(x for x in v1["sections"] if x["section_code"] == "stakeholders")["body"]
    sec = {x["section_code"]: x for x in v1["sections"]}
    assert sec["users_methodology"]["body"].count("Scrum") >= 1 and sec["users_methodology"]["source"] == "fixed"
    assert sec["functional"]["body"].startswith("- Loading Level") and sec["scope"]["body"] is None
    assert [sec[c]["chapter"] for c in ("purpose", "scenario_steps", "acceptance")] == [1, 2, 3]
    assert new_version(admin, sid, expect=409)["error"]["code"] == "draft_exists"
    v1 = save(admin, sid, v1, {"functional": "يسجل النظام قرار المتدرب", "scope": "نطاق محدد"})
    assert save(admin, sid, {**v1, "version": 1}, {"scope": "x"}, expect=409)["error"]["code"] == "version_conflict"
    assert save(admin, sid, v1, {"unknown": "x"}, expect=422)["error"]["code"] == "invalid_section"

    # approval needs a CLOSED requirements-approval meeting with signed minutes
    d = meeting(admin, sid, "requirements_approval")
    open_mtg = mid_of(d, "requirements_approval")["id"]
    assert approve(admin, sid, v1, open_mtg, expect=409)["error"]["code"] == "meeting_required"
    dev_mtg = mid_of(meeting(admin, sid, "developers"), "developers")
    close(admin, sid, dev_mtg)
    assert approve(admin, sid, v1, dev_mtg["id"], expect=409)["error"]["code"] == "meeting_required"
    mtg = req_meeting(admin, sid)
    assert [m["id"] for m in srs(admin, sid)["meetings"]] == [mtg]
    out = approve(admin, sid, v1, mtg)
    a1 = out["versions"][0]
    assert a1["status"] == "approved" and a1["approval_mtg_id"] == mtg and len(a1["minutes_sha256"]) == 64
    assert len(a1["content_sha256"]) == 64 and a1["entity_approver"] == "ممثل الجهة – مدير الإدارة"
    assert out["meetings"] == []  # a meeting approves one version only

    # approved = immutable, even for the administrator, independent from data_status
    v1 = version(admin, sid, a1["id"])
    assert save(admin, sid, v1, {"scope": "تعديل بعد الاعتماد"}, expect=409)["error"]["code"] == "srs_locked"
    assert approve(admin, sid, v1, mtg, expect=409)["error"]["code"] == "srs_locked"
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE scenarios SET data_status = 'approved' WHERE id = :i"), {"i": sid})
    # any edit after approval = a new draft version copied from the approved one
    v2 = version(admin, sid, new_version(admin, sid, change_summary="إضافة متطلب")["created_id"])
    assert v2["version_no"] == 2 and v2["status"] == "draft"
    assert next(x for x in v2["sections"] if x["section_code"] == "scope")["body"] == "نطاق محدد"
    v2 = save(admin, sid, v2, {"scope": "نطاق موسع"})
    assert approve(admin, sid, v2, mtg, expect=409)["error"]["code"] == "meeting_required"  # already used
    out = approve(admin, sid, v2, req_meeting(admin, sid))
    assert [(v["version_no"], v["status"]) for v in out["versions"]] == [(2, "approved"), (1, "superseded")]
    assert next(x for x in version(admin, sid, a1["id"])["sections"] if x["section_code"] == "scope")["body"] == "نطاق محدد"
    acts = [x["action"] for x in admin.get("/api/audit-logs", params={"entity_type": "srs_document"}).json()["items"]]
    assert {"srs_create", "srs_update", "srs_approve"} <= set(acts)


def test_inventory_card_can_have_srs(admin):
    # 2.1.0: existing (imported) scenarios document their SRS too.
    inv = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو قائم"}).json()["id"]
    d = srs(admin, inv)
    assert d["available"] and d["can"]["create"]
    v = version(admin, inv, new_version(admin, inv)["created_id"])
    save(admin, inv, v, {"scope": "نطاق السيناريو القائم"})
    d = srs(admin, inv)
    assert [x["status"] for x in d["versions"]] == ["draft"] and d["can"]["export"] and not d["can"]["create"]
    r = admin.get(f"/api/scenarios/{inv}/srs/{v["id"]}/export")
    assert r.status_code == 200


# ------------------------------------------------------------------ separation of duties
def test_self_approval_warn_and_enforce(admin, make_user):
    head = make_user("head.srs", ["section_head"])
    sid = approved_request(admin)
    mtg = req_meeting(admin, sid)
    v = version(admin, sid, new_version(admin, sid)["created_id"])
    v = save(admin, sid, v, {"scope": "نطاق"})
    set_sod(admin, "enforce")
    assert approve(admin, sid, v, mtg, expect=403)["error"]["code"] == "sod_enforced"
    set_sod(admin, "warn")
    assert approve(admin, sid, v, mtg, expect=409)["error"]["code"] == "self_approval_reason_required"
    out = approve(admin, sid, v, mtg, self_approval_reason="لا يوجد معتمد آخر هذا الأسبوع")
    assert out["versions"][0]["self_approved"] is True and out["versions"][0]["sod_mode"] == "warn"
    # another person approves without any reason and is not flagged
    v2 = version(admin, sid, new_version(admin, sid)["created_id"])
    v2 = save(admin, sid, v2, {"scope": "نطاق 2"})
    set_sod(admin, "enforce")
    out = approve(head, sid, v2, req_meeting(admin, sid))
    assert out["versions"][0]["status"] == "approved" and out["versions"][0]["self_approved"] is False


# ------------------------------------------------------------------ storyboard
def test_storyboard_images_stable_ids_snapshot_and_auto_draft(admin):
    sid = approved_request(admin)
    # image rules: PNG/JPG/WEBP only, never SVG; metadata removed
    img(admin, sid, "x.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        "image/svg+xml", expect=422)
    pdf = img(admin, sid, "x.pdf", b"%PDF-1.4\n", "application/pdf", expect=422)
    assert pdf["error"]["code"] == "image_type"
    assert img(admin, sid, "fake.png", b"not a png at all", expect=422)["error"]["code"] == "file_signature"
    p = img(admin, sid)
    raw = admin.get(f"/api/attachments/{p['id']}/download").content
    assert raw.startswith(b"\x89PNG") and b"tEXt" not in raw and b"Secret Person" not in raw and b"IDAT" in raw
    j = img(admin, sid, "photo.jpg", jpeg_with_exif(), "image/jpeg")
    raw = admin.get(f"/api/attachments/{j['id']}/download").content
    assert raw.startswith(b"\xff\xd8") and b"GPS-LOCATION-SECRET" not in raw and raw.endswith(b"\xff\xd9")
    assert b"JFIF" in raw

    out = storyboard(admin, sid, [
        {"title": "الوصول إلى الموقع", "description": "وصف", "interactions": "لمس الباب", "decision_points": "الدخول أم الانتظار",
         "feedback": "تنبيه صوتي", "image_att_id": p["id"]},
        {"title": "تقييم المصاب", "image_att_id": j["id"]}])
    scenes = out["storyboard"]["scenes"]
    assert [s["image_name"] for s in scenes] == ["scene.png", "photo.jpg"]
    design = card(admin, sid)["sections"]["design"]
    assert design["scenes_count"] == 2
    # the design tab saves title/description only: ids keep the image and storyboard fields
    r = admin.put(f"/api/scenarios/{sid}/design", json={"version": design["version"], "scenes_count": 99, "scenes": [
        {"id": scenes[1]["id"], "title": "تقييم المصاب (معدل)"}, {"id": scenes[0]["id"], "title": "الوصول", "description": "وصف"},
        {"title": "مشهد جديد"}]})
    assert r.status_code == 200, r.text
    after = srs(admin, sid)["storyboard"]["scenes"]
    assert [s["title"] for s in after] == ["تقييم المصاب (معدل)", "الوصول", "مشهد جديد"]
    assert after[0]["id"] == scenes[1]["id"] and after[0]["image_att_id"] == j["id"]
    assert after[1]["image_att_id"] == p["id"] and after[1]["interactions"] == "لمس الباب"
    assert card(admin, sid)["sections"]["design"]["scenes_count"] == 3  # derived, the sent 99 is ignored
    # a scene image in use cannot be archived (A1)
    r = admin.post(f"/api/attachments/{p['id']}/archive", json={})
    assert r.status_code == 403 and r.json()["error"]["code"] == "attachment_locked"
    # images of another scenario are refused
    other = approved_request(admin, "طلب آخر")
    foreign = img(admin, other)
    storyboard(admin, sid, [{"title": "س", "image_att_id": foreign["id"]}], expect=422)

    # approval freezes the storyboard; a later storyboard edit opens a new draft automatically
    v = version(admin, sid, new_version(admin, sid)["created_id"])
    assert v["scenes_frozen"] is False and len(v["scenes"]) == 3
    v = save(admin, sid, v, {"scope": "نطاق"})
    set_sod(admin, "off")
    out = approve(admin, sid, v, req_meeting(admin, sid))
    assert out["storyboard"]["approved_exists"]
    assert card(admin, sid)["sections"]["design"]["has_storyboard"] is True
    out = storyboard(admin, sid, [{"id": after[0]["id"], "title": "مشهد واحد فقط"}])
    assert [(x["version_no"], x["status"]) for x in out["versions"]] == [(2, "draft"), (1, "approved")]
    frozen = version(admin, sid, out["versions"][1]["id"])
    assert frozen["scenes_frozen"] and [s["title"] for s in frozen["scenes"]] == \
        ["تقييم المصاب (معدل)", "الوصول", "مشهد جديد"]
    assert frozen["scenes"][1]["image_sha256"] == p["sha256"]
    # p is no longer in the live storyboard but stays locked as part of the approved version
    r = admin.post(f"/api/attachments/{p['id']}/archive", json={})
    assert r.status_code == 403
    # storyboard edits are process records: allowed on an approved card, workflow untouched
    with get_engine().begin() as conn:
        conn.execute(text("UPDATE scenarios SET data_status = 'approved' WHERE id = :i"), {"i": sid})
    storyboard(admin, sid, [{"id": after[0]["id"], "title": "مشهد معدل على بطاقة معتمدة"}])
    img(admin, sid, "late.png")
    assert card(admin, sid)["basic"]["data_status"] == "approved"


# ------------------------------------------------------------------ export
def test_word_export_is_valid_rtl_docx_with_status_and_images(admin):
    sid = approved_request(admin)
    p = img(admin, sid)
    storyboard(admin, sid, [{"title": "المشهد الأول", "feedback": "رسالة <b>عريضة</b> & رمز", "image_att_id": p["id"]}])
    v = version(admin, sid, new_version(admin, sid, language="en")["created_id"])
    v = save(admin, sid, v, {"functional": "متطلب 1\nمتطلب 2 \x07 مع رمز تحكم"})
    r = admin.get(f"/api/scenarios/{sid}/srs/{v['id']}/export", params={"format": "docx"})
    assert r.status_code == 200, r.text
    assert "-v1-draft.docx" in r.headers["content-disposition"]
    doc = Document(io.BytesIO(r.content))
    texts = "\n".join(p.text for p in doc.paragraphs)
    assert "3.2  Functional Requirements" in texts and "متطلب 2" in texts and "\x07" not in texts
    assert "1.1  Purpose" in texts and "3.7  متطلبات السيناريو بالعربية" in texts and "صفحة الاعتماد" in texts
    assert "Revision History" in texts and "توقيع رئيس قسم التصميم" in "\n".join(
        c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "المشهد 1: المشهد الأول" in texts and "رسالة <b>عريضة</b> & رمز" in texts
    assert "مسودة" in doc.sections[0].header.paragraphs[-1].text
    assert len(doc.inline_shapes) == 1
    ar = next(p for p in doc.paragraphs if p.text.startswith("3.7"))
    assert ar._p.pPr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidi") is not None
    assert not doc.inline_shapes[0]._inline.graphic is None
    set_sod(admin, "off")
    approve(admin, sid, v, req_meeting(admin, sid))
    r = admin.get(f"/api/scenarios/{sid}/srs/{v['id']}/export")
    doc = Document(io.BytesIO(r.content))
    assert "-v1-approved.docx" in r.headers["content-disposition"]
    assert "معتمدة – الإصدار 1" in doc.sections[0].header.paragraphs[-1].text
    assert admin.post(f"/api/scenarios/{sid}/srs/{v['id']}/print-log", json={}).status_code == 200
    fmts = [json.loads(x["changes"])["format"] for x in admin.get("/api/audit-logs", params={"entity_type": "srs_document"}).json()["items"]
            if x["action"] == "srs_export"]
    assert sorted(fmts) == ["docx", "docx", "print"]


# ------------------------------------------------------------------ handover warning, permissions
def test_handover_warns_without_approved_srs(admin):
    sid = approved_request(admin)
    meeting(admin, sid, "developers")
    d = dev(admin, sid)
    assert d["srs_approved"] is False
    handover(admin, sid, override_reason="تسليم عاجل دون اختبار قبول")  # not blocked by the missing SRS
    h = next(x for x in admin.get("/api/audit-logs", params={"entity_type": "scenario_handover"}).json()["items"])
    assert json.loads(h["changes"])["srs_approved_version"] is None


def test_permissions(admin, make_user):
    prog = make_user("prog.srs", ["programmer"])
    viewer = make_user("viewer.srs", ["viewer"])
    emp = make_user("emp.srs", ["employee"])
    sid = approved_request(admin)
    assert prog.get(f"/api/scenarios/{sid}/srs").status_code == 404  # not assigned
    assert admin.post("/api/assignments", json={"scenario_id": sid, "assignee_id": prog.user["id"],
                                                "sections": ["technical"]}).status_code == 201
    d = srs(prog, sid)
    assert d["can"]["edit"] and not d["can"]["approve"] and d["can"]["upload"]
    v = version(prog, sid, new_version(prog, sid)["created_id"])
    v = save(prog, sid, v, {"scope": "كتبه المبرمج"})
    mtg = req_meeting(admin, sid)
    approve(prog, sid, v, mtg, expect=403)
    assert viewer.post(f"/api/scenarios/{sid}/srs", json={}).status_code == 403
    assert viewer.put(f"/api/scenarios/{sid}/storyboard", json={"version": 0, "scenes": []}).status_code == 403
    v = version(admin, sid, v["id"])
    assert viewer.get(f"/api/scenarios/{sid}/srs/{v['id']}/export").status_code == 200  # documents.view
    # the employee who did not edit it approves (sees the card because assigned)
    admin.post("/api/assignments", json={"scenario_id": sid, "assignee_id": emp.user["id"], "sections": ["administrative"]})
    set_sod(admin, "enforce")
    assert approve(emp, sid, v, mtg)["versions"][0]["approved_by_name"] == emp.user["full_name"]


def test_upgrade_grants_srs_permissions_to_existing_roles(db):
    new = list(db.scalars(select(Permission.id).where(Permission.code.in_(SRS_PERMS))))
    db.execute(delete(RolePermission).where(RolePermission.permission_id.in_(new)))
    db.execute(delete(Permission).where(Permission.id.in_(new)))
    db.commit()
    bootstrap(db)
    db.expire_all()
    have = {code: {p.code for p in db.scalar(select(Role).where(Role.code == code)).permissions}
            for code in ("admin", "section_head", "employee", "programmer", "reviewer", "viewer")}
    assert SRS_PERMS <= have["admin"] and SRS_PERMS <= have["section_head"] and SRS_PERMS <= have["employee"]
    assert "srs.edit" in have["programmer"] and "srs.approve" not in have["programmer"]
    assert not (SRS_PERMS & (have["reviewer"] | have["viewer"]))


# ------------------------------------------------------------------ migration 0009 up / down
def test_migration_0009_up_and_down(admin):
    sid = approved_request(admin)
    p = img(admin, sid)
    storyboard(admin, sid, [{"title": "مشهد", "interactions": "تفاعل", "image_att_id": p["id"]}])
    new_version(admin, sid)
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    try:
        command.downgrade(cfg, "0008")
        with eng.connect() as conn:
            tables = {r[0] for r in conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"))}
            cols = {r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'scenario_scenes'"))}
            titles = [r[0] for r in conn.execute(text("SELECT title FROM scenario_scenes"))]
        assert not {"srs_documents", "srs_sections", "srs_scenes"} & tables
        assert "image_att_id" not in cols and "interactions" not in cols and titles == ["مشهد"]
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            names = [r[0] for r in conn.execute(text(
                "SELECT conname FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid WHERE t.relname IN "
                "('srs_documents','srs_sections','srs_scenes') OR conname = 'fk_scene_image'"))]
            names += [r[0] for r in conn.execute(text(
                "SELECT indexname FROM pg_indexes WHERE tablename IN ('srs_documents','srs_sections','srs_scenes')"))]
        assert "fk_scene_image" in names and max(len(n) for n in names) <= 30, [n for n in names if len(n) > 30]
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()


def test_webp_metadata_chunks_are_removed():
    from app.services.image_meta import strip_webp
    ch = lambda k, d: k + struct.pack("<I", len(d)) + d + (b"\x00" if len(d) % 2 else b"")  # noqa: E731
    body = ch(b"VP8X", bytes([0x0C]) + bytes(9)) + ch(b"VP8L", b"\x2f\x00\x00\x00\x00") + ch(b"EXIF", b"GPS-SECRET") \
        + ch(b"XMP ", b"<x>name</x>")
    data = b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body
    out = strip_webp(data)
    assert b"GPS-SECRET" not in out and b"XMP " not in out and b"VP8L" in out
    assert struct.unpack("<I", out[4:8])[0] == len(out) - 8 and out[20] & 0x0C == 0


# ------------------------------------------------------------------ 2.1.0: document texts, print palette, migration 0012
def test_srs_document_settings_and_print_palette(admin, client, make_user):
    d = admin.get("/api/settings/srs-document").json()
    assert d["srs_language"] == "ar" and "قسم التصميم" in d["srs_dept_name"]  # 2.1.0: Arabic by default
    r = admin.put("/api/settings/srs-document", json={"srs_org_name": "جهة الاختبار", "srs_signatories": "أ\nب\nج\nد",
                                                      "srs_approval_text": "يعتمد {scenario} لصالح {entity} {x}"})
    assert r.status_code == 200, r.text
    assert r.json()["srs_org_name"] == "جهة الاختبار"
    assert admin.put("/api/settings/srs-document", json={"srs_signatories": "1\n2\n3\n4\n5"}).status_code == 422
    assert admin.put("/api/settings/srs-document", json={"srs_language": "fr"}).status_code == 422
    viewer = make_user("srsviewer", ["viewer"])
    assert viewer.get("/api/settings/srs-document").status_code == 403
    assert viewer.put("/api/settings/srs-document", json={"srs_org_name": "x"}).status_code == 403
    # print palette: defaults = approved colours, public (used by every printout), validated, saved with the UI config
    pub = client.get("/api/ui-config").json()["print"]
    assert pub["colors"] == {"navy": "#083858", "gold": "#C69B24", "red": "#981B32", "sky": "#D4E4F4"}
    assert pub["org_position"] == "below" and pub["org_name"] == "جهة الاختبار" and "جهة الاختبار" in pub["footer_text"]
    g = admin.get("/api/settings/ui").json()
    cfg = {**g["config"], "print": {"colors": {"navy": "#112233"}, "org_position": "above", "show_center": False, "footer_text": "تذييل"}}
    assert admin.put("/api/settings/ui", json={"config": cfg, "version": g["version"]}).status_code == 200
    pub = client.get("/api/ui-config").json()["print"]
    assert pub["colors"]["navy"] == "#112233" and pub["colors"]["gold"] == "#C69B24"
    assert pub["org_position"] == "above" and pub["center_name"] == "" and pub["footer_text"] == "تذييل"
    g = admin.get("/api/settings/ui").json()
    for bad in ({"colors": {"navy": "red"}}, {"org_position": "left"}):
        assert admin.put("/api/settings/ui", json={"config": {**g["config"], "print": bad}, "version": g["version"]}).status_code == 422
    # the Word export follows the palette, the header position and the footer
    sid = approved_request(admin)
    v = new_version(admin, sid)
    r = admin.get(f"/api/scenarios/{sid}/srs/{v['created_id']}/export")
    assert r.status_code == 200, r.text
    doc = Document(io.BytesIO(r.content))
    xml = doc.element.xml + "".join(t._tbl.xml for t in doc.tables)
    assert "112233" in xml and "083858" not in xml
    assert "تذييل" in "\n".join(p.text for p in doc.sections[0].footer.paragraphs)
    cover = doc.tables[0].rows[0].cells[1].paragraphs
    assert cover[0].text == "جهة الاختبار"  # org name above the title
    det = version(admin, sid, v["created_id"])
    assert det["template"]["print"]["org_position"] == "above" and det["template"]["signatories"] == ["أ", "ب", "ج", "د"]
    assert det["template"]["approval_text"].startswith("يعتمد ") and "{x}" in det["template"]["approval_text"]


def test_migration_0012_up_and_down(admin):
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    eng = get_engine()
    eng.dispose()
    q = text("SELECT code, is_active FROM reference_data WHERE category = 'srs_section'")
    try:
        command.downgrade(cfg, "0011")
        with eng.connect() as conn:
            rows = dict(conn.execute(q).all())
        # a fresh database is seeded with the 2.1.0 list only: the downgrade hides the new-only sections
        assert rows["learning_objectives"] is False and rows["requirements_ar"] is False and rows["functional"] is True
        command.upgrade(cfg, "head")
        with eng.connect() as conn:
            rows = dict(conn.execute(q).all())
        assert rows["learning_objectives"] is True and rows["requirements_ar"] is True and rows["functional"] is True
        assert rows.get("introduction") in (None, False)
    finally:
        command.upgrade(cfg, "head")
        eng.dispose()


def test_complete_scenario_file_word_export_with_plan_gantt_and_srs(admin, make_user):
    """2.1.0: one Word file = approved cover, parts sent by the print view, the SRS with its own cover."""
    sid = approved_request(admin)
    v = version(admin, sid, new_version(admin, sid)["created_id"])
    save(admin, sid, v, {"functional": "متطلب الملف الكامل"})
    parts = [
        {"kicker": "خطة العمل", "title": "خطة العمل والجدول الزمني", "blocks": [
            {"t": "sec", "text": "جدول المهام ومواعيد التسليم"},
            {"t": "grid", "heads": ["المهمة", "التسليم المخطط", "الحالة"], "rows": [["التصميم", "2026-02-10", "منجزة"]]},
            {"t": "gantt", "rows": [["التصميم", "2026-01-05", "2026-02-10", "done"], ["البرمجة", "2026-02-11", "2026-04-30", "late"],
                                    ["بلا تواريخ", "", "", "planned"]]},
        ]},
        {"title": "البيانات الأساسية", "blocks": [
            {"t": "kv", "rows": [["اسم السيناريو", "سيناريو <script>x</script> & رمز \x07"], ["فارغ", None]]},
            {"t": "box", "text": "سطر 1\nسطر 2"},
            {"t": "dec", "heads": ["اعتماد", "رفض"], "on": [True, False]},
            {"t": "sigs", "heads": ["رئيس قسم التصميم"]},
            {"t": "note", "text": "ملاحظة"},
        ]},
    ]
    r = admin.post(f"/api/scenarios/{sid}/dossier/export", json={"parts": parts, "srs_id": v["id"]})
    assert r.status_code == 200, r.text
    assert "Complete-File.docx" in r.headers["content-disposition"]
    doc = Document(io.BytesIO(r.content))
    texts = "\n".join(p.text for p in doc.paragraphs)
    cells = "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    assert "1. خطة العمل والجدول الزمني" in texts and "2. البيانات الأساسية" in texts
    assert "ملف السيناريو الكامل" in cells                       # dossier cover
    assert "وثيقة متطلبات البرمجيات · SRS" in cells               # the SRS keeps its own cover
    assert "3. وثيقة المتطلبات – الإصدار 1" in texts and "متطلب الملف الكامل" in texts
    assert "سيناريو <script>x</script> & رمز " in cells and "\x07" not in cells
    assert "يناير 26" in cells and "أبريل 26" in cells             # gantt month columns
    assert "☑ اعتماد" in cells and "رئيس قسم التصميم" in cells
    assert "ملف السيناريو الكامل" in doc.sections[0].header.paragraphs[-1].text
    # validation: unknown block type and oversize lists are refused; another scenario's SRS is not found
    assert admin.post(f"/api/scenarios/{sid}/dossier/export", json={"parts": [{"title": "x", "blocks": [{"t": "html"}]}]}).status_code == 422
    assert admin.post(f"/api/scenarios/{sid}/dossier/export", json={"parts": [{"title": "x"}] * 41}).status_code == 422
    other = approved_request(admin)
    assert admin.post(f"/api/scenarios/{other}/dossier/export", json={"parts": [], "srs_id": v["id"]}).status_code == 404
    assert admin.post(f"/api/scenarios/{sid}/dossier/print-log", json={}).status_code == 200
    notes = [x["note"] for x in admin.get("/api/audit-logs", params={"entity_type": "scenario"}).json()["items"] if x["action"] == "export"]
    assert any("Word" in n for n in notes) and any("طباعة" in n for n in notes)
    # documents.view is required
    nodoc = make_user("nodoc1", ["programmer"])
    assert nodoc.post(f"/api/scenarios/{sid}/dossier/export", json={"parts": []}).status_code in (403, 404)


def test_arabic_is_the_default_language_and_kept_by_later_versions(admin):
    sid = approved_request(admin)
    v1 = version(admin, sid, new_version(admin, sid)["created_id"])
    assert v1["language"] == "ar" and v1["template"]["language"] == "ar"
    assert "الجهة الطالبة" in next(x for x in v1["sections"] if x["section_code"] == "stakeholders")["body"]
    r = admin.get(f"/api/scenarios/{sid}/srs/{v1['id']}/export", params={"format": "docx"})
    assert r.status_code == 200
    assert new_version(admin, sid, expect=422, language="fr")


def test_unapprove_returns_to_draft(admin):
    """2.1.0: revoke the approval of an SRS version; not while a newer draft exists."""
    sid = approved_request(admin)
    v = version(admin, sid, new_version(admin, sid)["created_id"])
    save(admin, sid, v, {"scope": "نطاق"})
    v = version(admin, sid, v["id"])
    approve(admin, sid, v, None)
    v = next(x for x in srs(admin, sid)["versions"] if x["id"] == v["id"])
    assert v["status"] == "approved"
    r = admin.post(f"/api/scenarios/{sid}/srs/{v['id']}/unapprove", json={"version": v["version"]})
    assert r.status_code == 200, r.text
    assert next(x for x in r.json()["versions"] if x["id"] == v["id"])["status"] == "draft"
