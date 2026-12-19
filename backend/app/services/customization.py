"""UI customisation (section 24) and the isolated demo display mode.

- `dashboard_settings` key "ui": colours, font, headings, menu labels, dashboard cards/charts (order,
  visibility, titles, chart type). Identity texts stay in `system_settings` (public settings).
- Logo: one PNG/JPEG file in <storage>/branding, served at /api/branding/logo.
- `demo_dashboard_settings` key "demo": {enabled, cards: {key: value}, charts: {key: [{label, value}]}}.
  Used only to render the dashboard while demo mode is on, always with a visible banner. KPI, report
  and real dashboard calculations never read it.
"""
import copy
import json
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, Conflict
from app.models.insights import DashboardSetting, DemoDashboardSetting
from app.models.system import SystemSetting
from app.security.deps import CurrentUser
from app.services import audit
from app.services.dashboard import CARDS, CHARTS  # noqa: F401  (re-exported for the API)

FONTS = {"IBM Plex Sans Arabic": "IBM Plex Sans Arabic (مضمن)", "Tahoma": "Tahoma (خط النظام)",
         "Segoe UI": "Segoe UI (خط النظام)", "Arial": "Arial (خط النظام)"}
COLOR_KEYS = {"navy": "#102B46", "blue": "#153550", "gold": "#BFA16A", "red": "#802D40", "bg": "#F1F4F8",
              "sidebar": "#102B46"}
MENU_IDS = ["dashboard", "calendar", "scenarios", "scenario-new", "assignments", "review", "evaluation", "improvements", "kpis",
            "reports", "documents", "users", "reference", "settings", "audit"]
# 2.1.0: palette and header layout of everything printed (SRS cover and document, stage prints, reports, Word
# export). Defaults = the colours approved by the owner on 2026-12-18. Independent of the interface colours.
PRINT_COLOR_KEYS = {"navy": "#083858", "gold": "#C69B24", "red": "#981B32", "sky": "#D4E4F4"}
ORG_POSITIONS = ("above", "below", "none")
DEFAULT_PRINT = {"colors": dict(PRINT_COLOR_KEYS), "org_position": "below", "show_center": True, "footer_text": ""}
IDENTITY_KEYS = ["system_name_ar", "system_name_en", "system_subtitle", "organization_name", "login_notice"]
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def default_ui() -> dict:
    return {
        "colors": dict(COLOR_KEYS),
        "font": {"family": "IBM Plex Sans Arabic", "size": 15},
        "headings": {"dashboard_title": "لوحة المعلومات",
                     "dashboard_intro": "مؤشرات السيناريوهات الافتراضية محسوبة مباشرة من قاعدة البيانات."},
        "menu_labels": {},
        "print": copy.deepcopy(DEFAULT_PRINT),
        "cards": [{"key": k, "title": t, "visible": True} for k, t, _ in CARDS],
        "charts": [{"key": k, "title": t, "visible": True, "type": ty} for k, t, ty, _ in CHARTS],
    }


def _row(db: Session, model, key: str):
    return db.get(model, key)


def get_ui(db: Session) -> tuple[dict, int]:
    r = _row(db, DashboardSetting, "ui")
    cfg = default_ui()
    if r is None:
        return cfg, 0
    saved = json.loads(r.value)
    cfg.update({k: v for k, v in saved.items() if k in cfg})
    # keep new cards/charts added by later versions
    for lst, keys in (("cards", [c[0] for c in CARDS]), ("charts", [c[0] for c in CHARTS])):
        have = {c["key"] for c in cfg[lst]}
        cfg[lst] = [c for c in cfg[lst] if c["key"] in keys] + [c for c in default_ui()[lst] if c["key"] not in have]
    return cfg, r.version


def _validate_ui(cfg: dict) -> dict:
    d = default_ui()
    out = copy.deepcopy(d)
    colors = cfg.get("colors") or {}
    for k in COLOR_KEYS:
        v = colors.get(k, d["colors"][k])
        if not isinstance(v, str) or not HEX.match(v):
            raise AppError(f"لون غير صالح: {k}", code="validation_error", status_code=422)
        out["colors"][k] = v.upper()
    font = cfg.get("font") or {}
    if font.get("family", d["font"]["family"]) not in FONTS:
        raise AppError("الخط غير مدعوم.", code="validation_error", status_code=422)
    size = int(font.get("size", 15))
    if not 13 <= size <= 18:
        raise AppError("حجم الخط بين 13 و18.", code="validation_error", status_code=422)
    out["font"] = {"family": font.get("family", d["font"]["family"]), "size": size}
    h = cfg.get("headings") or {}
    out["headings"] = {k: str(h.get(k) or d["headings"][k]).strip()[:300] for k in d["headings"]}
    out["print"] = _validate_print(cfg.get("print") or {})
    ml = cfg.get("menu_labels") or {}
    out["menu_labels"] = {k: str(v).strip()[:60] for k, v in ml.items() if k in MENU_IDS and str(v).strip()}
    allowed_types = {k: types for k, _, _, types in CHARTS}
    for lst, keys in (("cards", [c[0] for c in CARDS]), ("charts", [c[0] for c in CHARTS])):
        items = cfg.get(lst) or []
        seen = []
        for it in items:
            k = it.get("key")
            if k not in keys or k in [x["key"] for x in seen]:
                raise AppError("عنصر غير معروف في إعدادات اللوحة.", code="validation_error", status_code=422)
            title = str(it.get("title") or "").strip()[:120]
            if not title:
                raise AppError("لكل بطاقة أو رسم عنوان.", code="validation_error", status_code=422)
            entry = {"key": k, "title": title, "visible": bool(it.get("visible", True))}
            if lst == "charts":
                t = it.get("type") or "bar"
                if t not in allowed_types[k]:
                    raise AppError("نوع الرسم غير مناسب لهذا الرسم.", code="validation_error", status_code=422)
                entry["type"] = t
            seen.append(entry)
        missing = [x for x in d[lst] if x["key"] not in {s["key"] for s in seen}]
        out[lst] = seen + missing
    return out


def _validate_print(p: dict) -> dict:
    out = copy.deepcopy(DEFAULT_PRINT)
    colors = p.get("colors") or {}
    for k in PRINT_COLOR_KEYS:
        v = colors.get(k, out["colors"][k])
        if not isinstance(v, str) or not HEX.match(v):
            raise AppError(f"لون غير صالح في ألوان المطبوعات: {k}", code="validation_error", status_code=422)
        out["colors"][k] = v.upper()
    pos = p.get("org_position", out["org_position"])
    if pos not in ORG_POSITIONS:
        raise AppError("موضع اسم الجهة يجب أن يكون فوق العنوان أو تحته أو بدون.", code="validation_error", status_code=422)
    out["org_position"] = pos
    out["show_center"] = bool(p.get("show_center", True))
    out["footer_text"] = str(p.get("footer_text") or "").strip()[:200]
    return out


def print_config(db: Session) -> dict:
    """Print palette + header texts, for every printed page and the Word export (any signed-in user)."""
    from app.services.srs_template import doc_settings
    ui, _ = get_ui(db)
    p = _validate_print(ui.get("print") or {})
    cfg = doc_settings(db)
    p.update({"org_name": cfg["srs_org_name"], "center_name": cfg["srs_center_name"] if p["show_center"] else "",
              "dept_name": cfg["srs_dept_name"]})
    if not p["footer_text"]:
        p["footer_text"] = " · ".join(x for x in (p["org_name"], p["center_name"]) if x)
    return p


def save_ui(db: Session, cfg: dict, version: int, cu: CurrentUser, ip: str | None) -> dict:
    clean = _validate_ui(cfg)
    r = _row(db, DashboardSetting, "ui")
    if (r.version if r else 0) != version:
        raise Conflict("عدّل مستخدم آخر إعدادات الواجهة. حدّث الصفحة وأعد المحاولة.", code="version_conflict")
    before, _ = get_ui(db)
    if r is None:
        r = DashboardSetting(key="ui", value=json.dumps(clean, ensure_ascii=False), updated_by=cu.id)
        db.add(r)
    else:
        r.value, r.updated_by = json.dumps(clean, ensure_ascii=False), cu.id
    db.flush()
    changed = [k for k in clean if clean[k] != before.get(k)]
    audit.record(db, "settings_change", user=cu.user, entity_type="ui_settings", entity_label="تخصيص الواجهة", ip=ip,
                 note="أقسام معدلة: " + ("، ".join(changed) or "لا شيء"))
    db.commit()
    return clean


def reset_ui(db: Session, cu: CurrentUser, ip: str | None) -> None:
    r = _row(db, DashboardSetting, "ui")
    if r is not None:
        db.delete(r)
    remove_logo(db, cu, ip, commit=False)
    audit.record(db, "settings_change", user=cu.user, entity_type="ui_settings", entity_label="تخصيص الواجهة", ip=ip,
                 note="استعادة التصميم الافتراضي")
    db.commit()


# ------------------------------------------------------------------ identity texts (system_settings)
def save_identity(db: Session, data: dict, cu: CurrentUser, ip: str | None) -> None:
    changes = {}
    for k in IDENTITY_KEYS:
        if k not in data:
            continue
        v = (data[k] or "").strip()
        if k in ("system_name_ar",) and not v:
            raise AppError("اسم النظام بالعربية إلزامي.", code="validation_error", status_code=422)
        row = db.get(SystemSetting, k)
        if row is not None and row.value != v:
            changes[k] = {"from": row.value, "to": v}
            row.value, row.updated_by = v[:1000], cu.id
    db.flush()
    if changes:
        audit.record(db, "settings_change", user=cu.user, entity_type="system_settings", entity_label="الهوية",
                     ip=ip, changes=changes)
    db.commit()


# ------------------------------------------------------------------ logo
def _branding_dir() -> Path:
    p = Path(get_settings().storage_dir) / "branding"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logo_path() -> Path | None:
    for ext in ("png", "jpg"):
        p = _branding_dir() / f"logo.{ext}"
        if p.exists():
            return p
    return None


def save_logo(db: Session, content: bytes, cu: CurrentUser, ip: str | None) -> None:
    if len(content) > 1024 * 1024:
        raise AppError("حجم الشعار يتجاوز 1 ميجابايت.", code="file_too_large", status_code=422)
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif content.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    else:
        raise AppError("يقبل الشعار بصيغة PNG أو JPG فقط.", code="bad_file_type", status_code=422)
    for old in _branding_dir().glob("logo.*"):
        old.unlink()
    (_branding_dir() / f"logo.{ext}").write_bytes(content)
    audit.record(db, "upload", user=cu.user, entity_type="ui_settings", entity_label="شعار معتمد", ip=ip)
    db.commit()


def remove_logo(db: Session, cu: CurrentUser, ip: str | None, commit: bool = True) -> None:
    removed = False
    for old in _branding_dir().glob("logo.*"):
        old.unlink()
        removed = True
    if removed:
        audit.record(db, "archive", user=cu.user, entity_type="ui_settings", entity_label="شعار معتمد", ip=ip)
    if commit:
        db.commit()


def public_config(db: Session) -> dict:
    ui, _ = get_ui(db)
    identity = {r.key: r.value for r in db.scalars(select(SystemSetting).where(SystemSetting.key.in_(IDENTITY_KEYS)))}
    return {"colors": ui["colors"], "font": ui["font"], "headings": ui["headings"],
            "menu_labels": ui["menu_labels"], "print": print_config(db), "identity": identity, "has_logo": logo_path() is not None,
            "demo_mode": get_demo(db)[0]["enabled"]}


# ------------------------------------------------------------------ demo display mode
def get_demo(db: Session) -> tuple[dict, int]:
    r = _row(db, DemoDashboardSetting, "demo")
    base = {"enabled": False, "cards": {}, "charts": {}}
    if r is None:
        return base, 0
    base.update(json.loads(r.value))
    return base, r.version


def save_demo(db: Session, data: dict, version: int, cu: CurrentUser, ip: str | None) -> dict:
    card_keys = {k for k, *_ in CARDS}
    chart_keys = {k for k, *_ in CHARTS}
    cards = {}
    for k, v in (data.get("cards") or {}).items():
        if k not in card_keys:
            raise AppError("بطاقة غير معروفة.", code="validation_error", status_code=422)
        if v in (None, ""):
            continue
        try:
            num = float(v)
        except (TypeError, ValueError):
            raise AppError("قيم البطاقات أرقام فقط.", code="validation_error", status_code=422) from None
        if num < 0 or (k == "inventory_pct" and num > 100):
            raise AppError("قيمة خارج النطاق.", code="validation_error", status_code=422)
        cards[k] = int(num) if num.is_integer() else round(num, 1)
    charts = {}
    for k, items in (data.get("charts") or {}).items():
        if k not in chart_keys:
            raise AppError("رسم غير معروف.", code="validation_error", status_code=422)
        clean = []
        for it in (items or [])[:20]:
            label = str(it.get("label") or "").strip()[:80]
            try:
                val = float(it.get("value"))
            except (TypeError, ValueError):
                raise AppError("قيم الرسوم أرقام فقط.", code="validation_error", status_code=422) from None
            if label and val >= 0:
                clean.append({"label": label, "value": int(val) if val.is_integer() else round(val, 1)})
        if clean:
            charts[k] = clean
    payload = {"enabled": bool(data.get("enabled")), "cards": cards, "charts": charts}
    r = _row(db, DemoDashboardSetting, "demo")
    if (r.version if r else 0) != version:
        raise Conflict("عدّل مستخدم آخر إعدادات وضع العرض التجريبي. حدّث الصفحة.", code="version_conflict")
    before, _ = get_demo(db)
    if r is None:
        db.add(DemoDashboardSetting(key="demo", value=json.dumps(payload, ensure_ascii=False), updated_by=cu.id))
    else:
        r.value, r.updated_by = json.dumps(payload, ensure_ascii=False), cu.id
    db.flush()
    if before["enabled"] != payload["enabled"]:
        audit.record(db, "settings_change", user=cu.user, entity_type="demo_mode", ip=ip,
                     entity_label="وضع العرض التجريبي", note="تشغيل" if payload["enabled"] else "إيقاف")
    else:
        audit.record(db, "settings_change", user=cu.user, entity_type="demo_mode", ip=ip,
                     entity_label="وضع العرض التجريبي", note="تعديل قيم العرض")
    db.commit()
    return payload


def demo_dashboard(db: Session) -> dict:
    d, _ = get_demo(db)
    return {"cards": {k: {"value": v} for k, v in d["cards"].items()},
            "charts": {k: v for k, v in d["charts"].items()}}
