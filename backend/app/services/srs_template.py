"""2.1.0: the owner's SRS template (decision of 2026-12-18, see docs/SRS_TEMPLATE.md).

The structure keeps the owner's three chapters (Introduction / Overall Description / Requirements Specification),
adds the sections the owner approved (learning objectives, references, operation modes, assessment, constraints,
acceptance criteria) and generates the parts that never need typing: cover with the document information,
revision history, storyboard annex, Arabic approval page with the three signatures.

- SECTIONS: the default `srs_section` reference list. `description` of each reference row holds the section's
  default text (fixed paragraphs such as the development methodology). The administrator edits it from the
  reference-data screen; a new first draft copies it (pre-fill from the card wins when the card has data).
- CHAPTER: chapter of every known section code (sections added by the administrator go to chapter 3).
- DOC_SETTINGS: texts of the cover and the approval page (system_settings, group "srs").
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.system import SystemSetting
from app.security.deps import CurrentUser
from app.services import audit

from app.services.srs_catalog import (  # noqa: F401 - re-exported
    ARABIC_SECTIONS, CHAPTER, CHAPTERS, FIXED_EN, LEGACY_CHAPTER, LEGACY_CODES, SECTIONS, SOURCE, chapter_of,
)

# ------------------------------------------------------------------ cover / approval page texts
DOC_SETTINGS: dict[str, tuple[str, str]] = {
    "srs_org_name": ("أكاديمية سيف بن زايد للعلوم الشرطية والأمنية", "اسم الجهة في الغلاف"),
    "srs_center_name": ("مركز التدريب الافتراضي", "اسم المركز في الغلاف"),
    "srs_dept_name": ("قسم التصميم", "اسم القسم في الغلاف"),
    "srs_doc_title": ("وثيقة متطلبات مشروع سيناريو", "بداية عنوان الوثيقة (يضاف بعدها اسم السيناريو)"),
    "srs_approval_text": (
        "تمت الموافقة على متطلبات مشروع {scenario} ومراجعتها من قبل {entity}، وعليه سيبدأ التصميم والتطوير من قبل "
        "{dept} في {center} بـ{org}.", "نص صفحة الاعتماد"),
    "srs_signatories": ("توقيع الجهة الطالبة للخدمة\nتوقيع رئيس قسم التصميم\nتوقيع مدير مركز التدريب الافتراضي",
                        "جهات التوقيع (سطر لكل جهة، حتى 4)"),
    "srs_language": ("ar", "اللغة الافتراضية للوثائق الجديدة: ar (عربي كامل) أو en (إنجليزي مع الأجزاء العربية)"),
}
LANGUAGES = ("en", "ar")
PLACEHOLDERS = ("{scenario}", "{entity}", "{dept}", "{center}", "{org}")


def doc_settings(db: Session) -> dict:
    rows = {r.key: r.value for r in db.scalars(select(SystemSetting).where(SystemSetting.key.in_(DOC_SETTINGS)))}
    out = {k: (rows.get(k) if rows.get(k) not in (None, "") else d) for k, (d, _) in DOC_SETTINGS.items()}
    if out["srs_language"] not in LANGUAGES:
        out["srs_language"] = "ar"
    return out


def signatories(cfg: dict) -> list[str]:
    return [x.strip() for x in (cfg.get("srs_signatories") or "").splitlines() if x.strip()][:4]


def approval_text(cfg: dict, scenario: str, entity: str | None) -> str:
    vals = {"scenario": scenario, "entity": entity or "الجهة الطالبة", "dept": cfg["srs_dept_name"],
            "center": cfg["srs_center_name"], "org": cfg["srs_org_name"]}
    text = cfg["srs_approval_text"]
    for k, v in vals.items():  # plain replacement: no format() on administrator text
        text = text.replace("{" + k + "}", v)
    return text


def save_doc_settings(db: Session, data: dict, cu: CurrentUser, ip) -> dict:
    changes = {}
    for key, value in data.items():
        if key not in DOC_SETTINGS or value is None:
            continue
        value = value.strip()
        if key == "srs_language" and value not in LANGUAGES:
            raise AppError("لغة الوثيقة يجب أن تكون en أو ar.", code="invalid_setting", status_code=422)
        if key == "srs_signatories" and len([x for x in value.splitlines() if x.strip()]) > 4:
            raise AppError("الحد الأقصى أربع جهات توقيع.", code="invalid_setting", status_code=422)
        row = db.get(SystemSetting, key)
        before = row.value if row else None
        if row is None:
            row = SystemSetting(key=key, value=value, value_type="string", group_code="srs",
                                label_ar=DOC_SETTINGS[key][1], is_public=False)
            db.add(row)
        if before != value:
            row.value, row.updated_by = value, cu.id
            changes[key] = True
    if changes:
        audit.record(db, "settings_change", user=cu.user, ip=ip, entity_type="system_settings",
                     entity_label="إعدادات وثيقة المتطلبات", changes=changes)
    db.commit()
    return doc_settings(db)


def public_info(db: Session) -> dict:
    return {**doc_settings(db), "labels": {k: v[1] for k, v in DOC_SETTINGS.items()}}
