"""Release 2.1.0: register of scenario files (owner's request 2026-12-19).

For each kind of file (source project, runnable build, 3D models, audio, video, design, data, licenses, documents)
the card records where it is kept (server folder, disk, Git, cloud, vendor), the path or link, version, who holds
it and the last backup date. Files are never uploaded. The file kinds are a reference list the admin can edit.

Revision ID: 0017
Revises: 0016
"""
import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

_INSERT = ("INSERT INTO reference_data (id, category, code, name_ar, name_en, sort_order, is_active, is_system, is_demo, "
           "created_at, updated_at, version) SELECT gen_random_uuid(), 'scenario_file_type', '{code}', '{ar}', '{en}', "
           "{order}, true, true, false, now(), now(), 1 WHERE NOT EXISTS (SELECT 1 FROM reference_data "
           "WHERE category = 'scenario_file_type' AND code = '{code}')")


def upgrade() -> None:
    op.create_table(
        "scenario_files",
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("file_type_id", sa.Uuid(), nullable=True),
        sa.Column("storage_type", sa.String(length=30), nullable=True),
        sa.Column("location", sa.String(length=1000), nullable=True),
        sa.Column("file_version", sa.String(length=50), nullable=True),
        sa.Column("holder", sa.String(length=200), nullable=True),
        sa.Column("last_backup_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["file_type_id"], ["reference_data.id"], name=op.f("fk_scenario_files_file_type_id")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_scenario_files_scenario_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_files")),
    )
    op.create_index("ix_scenario_files_scenario", "scenario_files", ["scenario_id"], unique=False)
    op.execute(_INSERT.format(code='source_project', ar='المشروع المصدري (Unity / Unreal)', en='Source project (Unity / Unreal)', order=10))
    op.execute(_INSERT.format(code='build', ar='النسخة الجاهزة للتشغيل (APK / EXE)', en='Runnable build (APK / EXE)', order=20))
    op.execute(_INSERT.format(code='models_3d', ar='النماذج ثلاثية الأبعاد', en='3D models', order=30))
    op.execute(_INSERT.format(code='audio', ar='الصوتيات', en='Audio', order=40))
    op.execute(_INSERT.format(code='video', ar='الفيديو', en='Video', order=50))
    op.execute(_INSERT.format(code='design_ui', ar='ملفات التصميم والواجهات', en='Design and UI files', order=60))
    op.execute(_INSERT.format(code='data_files', ar='ملفات البيانات (الأسئلة والإعدادات)', en='Data files (questions, settings)', order=70))
    op.execute(_INSERT.format(code='licenses', ar='التراخيص والمكتبات المشتراة', en='Licenses and purchased assets', order=80))
    op.execute(_INSERT.format(code='documents', ar='الوثائق', en='Documents', order=90))


def downgrade() -> None:
    op.drop_index("ix_scenario_files_scenario", table_name="scenario_files")
    op.drop_table("scenario_files")
    op.execute("DELETE FROM reference_data WHERE category = 'scenario_file_type'")
