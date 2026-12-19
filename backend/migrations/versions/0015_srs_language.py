"""Release 2.1.0: each SRS version has its own language (ar or en); Arabic becomes the default.

Existing versions keep the language they were written in (the previous global setting, English by default).

Revision ID: 0015
Revises: 0014
"""
import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("srs_documents", sa.Column("language", sa.String(2), nullable=True))
    op.execute("UPDATE srs_documents SET language = COALESCE((SELECT value FROM system_settings "
               "WHERE key = 'srs_language' AND value IN ('ar', 'en')), 'en')")
    op.create_check_constraint(op.f("ck_srs_doc_language"), "srs_documents", "language IN ('ar', 'en')")
    # the owner's choice (2026-12-18): Arabic is the default for new documents, English stays available
    op.execute("UPDATE system_settings SET value = 'ar' WHERE key = 'srs_language'")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_srs_doc_language"), "srs_documents", type_="check")
    op.drop_column("srs_documents", "language")
