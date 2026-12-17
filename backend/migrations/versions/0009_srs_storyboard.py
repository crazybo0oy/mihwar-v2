"""Release 2.0.0 batch 3: requirements document (SRS) with versions + storyboard.

- srs_documents: SRS versions per card (draft / approved / superseded); approval stores the closed
  requirements-approval meeting and the SHA-256 of its signed minutes, plus a SHA-256 of the frozen content
- srs_sections: sections of each version (codes/titles copied from the reference list `srs_section`)
- srs_scenes: frozen storyboard snapshot taken at approval (with the SHA-256 of each scene image)
- scenario_scenes: storyboard columns interactions, decision_points, feedback, notes, image_att_id

Portable SQL only; every new name is <= 30 characters. No data back-fill is needed.

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

SCENE_COLS = ("interactions", "decision_points", "feedback", "notes")


def _audit(prefix: str) -> list:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("archived_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f(f"fk_{prefix}_created_by")),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name=op.f(f"fk_{prefix}_updated_by")),
        sa.ForeignKeyConstraint(["archived_by"], ["users.id"], name=op.f(f"fk_{prefix}_archived_by")),
    ]


def upgrade() -> None:
    for col in SCENE_COLS:
        op.add_column("scenario_scenes", sa.Column(col, sa.Text(), nullable=True))
    op.add_column("scenario_scenes", sa.Column("image_att_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f("fk_scene_image"), "scenario_scenes", "attachments", ["image_att_id"], ["id"])

    op.create_table(
        "srs_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("change_req_id", sa.Uuid(), nullable=True),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="draft", nullable=False),
        sa.Column("based_on_id", sa.Uuid(), nullable=True),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("last_edit_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approval_mtg_id", sa.Uuid(), nullable=True),
        sa.Column("minutes_att_id", sa.Uuid(), nullable=True),
        sa.Column("minutes_sha256", sa.String(length=64), nullable=True),
        sa.Column("entity_approver", sa.String(length=310), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=True),
        sa.Column("self_approved", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("self_appr_reason", sa.Text(), nullable=True),
        sa.Column("sod_mode", sa.String(length=10), nullable=True),
        *_audit("srs_doc"),
        sa.CheckConstraint("status IN ('draft','approved','superseded')", name=op.f("ck_srs_doc_status")),
        sa.UniqueConstraint("scenario_id", "version_no", name=op.f("uq_srs_doc_version")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_srs_doc_scenario")),
        sa.ForeignKeyConstraint(["change_req_id"], ["improvement_opportunities.id"],
                                name=op.f("fk_srs_doc_change_req")),
        sa.ForeignKeyConstraint(["based_on_id"], ["srs_documents.id"], name=op.f("fk_srs_doc_based_on")),
        sa.ForeignKeyConstraint(["last_edit_by"], ["users.id"], name=op.f("fk_srs_doc_last_edit")),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name=op.f("fk_srs_doc_approved_by")),
        sa.ForeignKeyConstraint(["approval_mtg_id"], ["scenario_meetings.id"], name=op.f("fk_srs_doc_mtg")),
        sa.ForeignKeyConstraint(["minutes_att_id"], ["attachments.id"], name=op.f("fk_srs_doc_minutes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_srs_documents")),
    )
    op.create_index("ix_srs_doc_change_req", "srs_documents", ["change_req_id"])

    op.create_table(
        "srs_sections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("srs_id", sa.Uuid(), nullable=False),
        sa.Column("section_code", sa.String(length=60), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("title_en", sa.String(length=200), nullable=True),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        *_audit("srs_sec"),
        sa.UniqueConstraint("srs_id", "section_code", name=op.f("uq_srs_sec_code")),
        sa.ForeignKeyConstraint(["srs_id"], ["srs_documents.id"], name=op.f("fk_srs_sec_doc")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_srs_sections")),
    )
    op.create_index("ix_srs_sec_doc", "srs_sections", ["srs_id", "sort_order"])

    op.create_table(
        "srs_scenes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("srs_id", sa.Uuid(), nullable=False),
        sa.Column("source_scene_id", sa.Uuid(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *[sa.Column(c, sa.Text(), nullable=True) for c in SCENE_COLS],
        sa.Column("image_att_id", sa.Uuid(), nullable=True),
        sa.Column("image_sha256", sa.String(length=64), nullable=True),
        *_audit("srs_scene"),
        sa.ForeignKeyConstraint(["srs_id"], ["srs_documents.id"], name=op.f("fk_srs_scene_doc")),
        sa.ForeignKeyConstraint(["image_att_id"], ["attachments.id"], name=op.f("fk_srs_scene_image")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_srs_scenes")),
    )
    op.create_index("ix_srs_scene_doc", "srs_scenes", ["srs_id", "sort_order"])


def downgrade() -> None:
    op.drop_index("ix_srs_scene_doc", table_name="srs_scenes")
    op.drop_table("srs_scenes")
    op.drop_index("ix_srs_sec_doc", table_name="srs_sections")
    op.drop_table("srs_sections")
    op.drop_index("ix_srs_doc_change_req", table_name="srs_documents")
    op.drop_table("srs_documents")
    op.drop_constraint(op.f("fk_scene_image"), "scenario_scenes", type_="foreignkey")
    op.drop_column("scenario_scenes", "image_att_id")
    for col in reversed(SCENE_COLS):
        op.drop_column("scenario_scenes", col)
