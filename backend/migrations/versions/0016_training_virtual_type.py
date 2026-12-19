"""Release 2.1.0: training type is only "تدريبي" or "تعليمي"; new "نوع التقنية الافتراضية" (virtual reality or
virtual scenario) right after it; one entity: the beneficiary equals the requesting entity (owner's request 2026-12-19).

Existing scenarios: a training type that names education or awareness becomes "تعليمي", any other becomes
"تدريبي"; the old training types are kept but switched off. The virtual type is filled from the technology:
virtual/augmented/mixed reality and 360 video -> virtual reality, any other technology -> virtual scenario.

Revision ID: 0016
Revises: 0015
"""
import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

_INSERT = ("INSERT INTO reference_data (id, category, code, name_ar, name_en, sort_order, is_active, is_system, is_demo, "
           "created_at, updated_at, version) SELECT gen_random_uuid(), '{cat}', '{code}', '{ar}', '{en}', {order}, true, "
           "true, false, now(), now(), 1 WHERE NOT EXISTS (SELECT 1 FROM reference_data WHERE category = '{cat}' "
           "AND code = '{code}')")
_ID = "(SELECT id FROM reference_data WHERE category = '{cat}' AND code = '{code}')"


def upgrade() -> None:
    for code, ar, en, order in (("training", "تدريبي", "Training", 10), ("educational", "تعليمي", "Educational", 20)):
        op.execute(_INSERT.format(cat="training_type", code=code, ar=ar, en=en, order=order))
        op.execute(f"UPDATE reference_data SET is_active = true WHERE category = 'training_type' AND code = '{code}'")
    old = ("SELECT id FROM reference_data WHERE category = 'training_type' AND code NOT IN ('training', 'educational')")
    op.execute(f"UPDATE scenarios SET training_type_id = {_ID.format(cat='training_type', code='educational')} "
               f"WHERE training_type_id IN ({old} AND (name_ar LIKE '%تعليم%' OR name_ar LIKE '%توعي%'))")
    op.execute(f"UPDATE scenarios SET training_type_id = {_ID.format(cat='training_type', code='training')} "
               f"WHERE training_type_id IN ({old})")
    op.execute("UPDATE reference_data SET is_active = false WHERE category = 'training_type' "
               "AND code NOT IN ('training', 'educational')")

    for code, ar, en, order in (("virtual_reality", "واقع افتراضي", "Virtual reality", 10),
                                ("virtual_scenario", "سيناريو افتراضي", "Virtual scenario", 20)):
        op.execute(_INSERT.format(cat="virtual_type", code=code, ar=ar, en=en, order=order))
    op.add_column("scenarios", sa.Column("virtual_type_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f("fk_scenarios_virtual_type_id"), "scenarios", "reference_data", ["virtual_type_id"], ["id"])
    tech = "SELECT scenario_id, technology_id FROM scenario_technical_details WHERE technology_id IS NOT NULL"
    reality = ("SELECT id FROM reference_data WHERE category = 'technology' AND (code IN ('vr', 'ar', 'mr', 'video_360') "
               "OR name_ar LIKE '%واقع%' OR lower(coalesce(name_en, '')) LIKE '%reality%')")
    op.execute(f"UPDATE scenarios s SET virtual_type_id = {_ID.format(cat='virtual_type', code='virtual_reality')} "
               f"FROM ({tech}) t WHERE t.scenario_id = s.id AND t.technology_id IN ({reality})")
    op.execute(f"UPDATE scenarios s SET virtual_type_id = {_ID.format(cat='virtual_type', code='virtual_scenario')} "
               f"FROM ({tech}) t WHERE t.scenario_id = s.id AND s.virtual_type_id IS NULL")


    # one entity: the beneficiary equals the requesting entity (an empty one takes the other's value)
    op.execute("UPDATE scenario_admin_details SET requesting_entity_id = beneficiary_entity_id "
               "WHERE requesting_entity_id IS NULL AND beneficiary_entity_id IS NOT NULL")
    op.execute("UPDATE scenario_admin_details SET beneficiary_entity_id = requesting_entity_id "
               "WHERE requesting_entity_id IS NOT NULL")


def downgrade() -> None:
    op.drop_constraint(op.f("fk_scenarios_virtual_type_id"), "scenarios", type_="foreignkey")
    op.drop_column("scenarios", "virtual_type_id")
    op.execute("DELETE FROM reference_data WHERE category = 'virtual_type'")
    op.execute("UPDATE reference_data SET is_active = true WHERE category = 'training_type'")
