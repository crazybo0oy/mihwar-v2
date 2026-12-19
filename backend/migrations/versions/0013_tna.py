"""Release 2.1.0: training needs analysis (TNA) document with versions.

- tna_documents: TNA versions per design-request card (draft / approved / superseded)
- tna_sections: sections of each version (fixed structure, title copied per version)

Portable SQL only; every new name is <= 30 characters. No data back-fill is needed.

Revision ID: 0013
Revises: 0012
"""
import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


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
    op.create_table(
        "tna_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=12), server_default="draft", nullable=False),
        sa.Column("based_on_id", sa.Uuid(), nullable=True),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("last_edit_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("entity_approver", sa.String(length=310), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=True),
        sa.Column("self_approved", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("self_appr_reason", sa.Text(), nullable=True),
        sa.Column("sod_mode", sa.String(length=10), nullable=True),
        *_audit("tna_doc"),
        sa.CheckConstraint("status IN ('draft','approved','superseded')", name=op.f("ck_tna_doc_status")),
        sa.UniqueConstraint("scenario_id", "version_no", name=op.f("uq_tna_doc_version")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_tna_doc_scenario")),
        sa.ForeignKeyConstraint(["based_on_id"], ["tna_documents.id"], name=op.f("fk_tna_doc_based_on")),
        sa.ForeignKeyConstraint(["last_edit_by"], ["users.id"], name=op.f("fk_tna_doc_last_edit")),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name=op.f("fk_tna_doc_approved_by")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tna_documents")),
    )
    op.create_table(
        "tna_sections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tna_id", sa.Uuid(), nullable=False),
        sa.Column("section_code", sa.String(length=60), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        *_audit("tna_sec"),
        sa.UniqueConstraint("tna_id", "section_code", name=op.f("uq_tna_sec_code")),
        sa.ForeignKeyConstraint(["tna_id"], ["tna_documents.id"], name=op.f("fk_tna_sec_doc")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tna_sections")),
    )
    op.create_index("ix_tna_sec_doc", "tna_sections", ["tna_id", "sort_order"])


def downgrade() -> None:
    op.drop_index("ix_tna_sec_doc", table_name="tna_sections")
    op.drop_table("tna_sections")
    op.drop_table("tna_documents")
