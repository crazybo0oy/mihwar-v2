"""Release 2.1.0: the owner's SRS template (data only, no schema change).

- reference list `srs_section`: the 2.0.0 default codes that the new template does not use are deactivated
  (documents that used them keep their copied sections). Codes kept by the new template (scope, stakeholders,
  functional, assessment, constraints, acceptance) get the new names, order and default text, unless the
  administrator had renamed them. The new codes themselves are inserted at start-up by the bootstrap
  (sync_reference_data), with their default text in `description`.
- The cover / approval-page texts live in system_settings (group "srs"); defaults apply until saved.

Revision ID: 0012
Revises: 0011
"""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

LEGACY = {  # code: (2.0.0 name_ar, name_en, sort_order)
    "introduction": ("المقدمة والغرض من الوثيقة", "Introduction and purpose", 10),
    "scope": ("نطاق السيناريو", "Scope", 20),
    "definitions": ("التعريفات والمصطلحات", "Definitions and terms", 30),
    "stakeholders": ("أصحاب المصلحة والفئة المستهدفة", "Stakeholders and target group", 40),
    "objectives": ("الأهداف التعليمية", "Learning objectives", 50),
    "functional": ("المتطلبات الوظيفية", "Functional requirements", 60),
    "non_functional": ("المتطلبات غير الوظيفية", "Non-functional requirements", 70),
    "scenario_flow": ("سير السيناريو", "Scenario flow", 80),
    "assessment": ("التقييم واحتساب النتائج", "Assessment and scoring", 90),
    "technical": ("المتطلبات الفنية والأجهزة", "Technical requirements and devices", 100),
    "constraints": ("القيود والافتراضات", "Constraints and assumptions", 110),
    "acceptance": ("معايير القبول", "Acceptance criteria", 120),
}
KEPT = {  # code: (new name_ar, name_en, sort_order, description)
    "scope": ("النطاق", "Scope of Project", 30, None),
    "stakeholders": ("أصحاب المصلحة", "Stakeholders", 40, None),
    "functional": ("المتطلبات الوظيفية", "Functional Requirements", 140,
                   "- Loading Level\n- Main UI\n- Game Level\n- Report Page"),
    "assessment": ("التقييم والتقرير", "Assessment and Reporting", 150, None),
    "constraints": ("القيود والاعتماديات", "Constraints and Dependencies", 170, None),
    "acceptance": ("معايير القبول", "Acceptance Criteria", 180, None),
}
NEW_ONLY = ("purpose", "learning_objectives", "deliverables", "references", "glossary", "doc_overview",
            "scenario_description", "scenario_steps", "operation_modes", "users_methodology",
            "interfaces_performance", "nonfunctional_safety", "requirements_ar")

ref = sa.table("reference_data", sa.column("category", sa.String), sa.column("code", sa.String),
               sa.column("name_ar", sa.String), sa.column("name_en", sa.String), sa.column("description", sa.Text),
               sa.column("sort_order", sa.Integer), sa.column("is_active", sa.Boolean),
               sa.column("is_system", sa.Boolean))


def _where(code: str):
    return sa.and_(ref.c.category == "srs_section", ref.c.code == code, ref.c.is_system.is_(True))


def upgrade() -> None:
    for code, (old_ar, _, _) in LEGACY.items():
        if code in KEPT:
            name_ar, name_en, order, desc = KEPT[code]
            op.execute(ref.update().where(_where(code), ref.c.name_ar == old_ar).values(
                name_ar=name_ar, name_en=name_en, sort_order=order))
            if desc:
                op.execute(ref.update().where(_where(code), ref.c.description.is_(None)).values(description=desc))
        else:
            op.execute(ref.update().where(_where(code)).values(is_active=False))
    for code in NEW_ONLY:  # after a downgrade + upgrade
        op.execute(ref.update().where(_where(code)).values(is_active=True))


def downgrade() -> None:
    for code, (old_ar, old_en, order) in LEGACY.items():
        if code in KEPT:
            op.execute(ref.update().where(_where(code), ref.c.name_ar == KEPT[code][0]).values(
                name_ar=old_ar, name_en=old_en, sort_order=order))
            if KEPT[code][3]:
                op.execute(ref.update().where(_where(code), ref.c.description == KEPT[code][3]).values(description=None))
        op.execute(ref.update().where(_where(code)).values(is_active=True))
    for code in NEW_ONLY:
        op.execute(ref.update().where(_where(code)).values(is_active=False))
