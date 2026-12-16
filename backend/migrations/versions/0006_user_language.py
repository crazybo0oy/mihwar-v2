"""Release 1.1.0: per-user interface language (Arabic RTL default, English LTR).

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("preferred_language", sa.String(length=2), server_default="ar", nullable=False))
    op.create_check_constraint(op.f("ck_users_lang"), "users", "preferred_language IN ('ar','en')")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_users_lang"), "users", type_="check")
    op.drop_column("users", "preferred_language")
