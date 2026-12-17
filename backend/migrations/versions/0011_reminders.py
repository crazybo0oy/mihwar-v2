"""Release 2.0.0 reminders: optional review date of a deferred design request.

- scenario_requests.review_date (DATE, nullable): set with the "defer" decision; when it is reached, a reminder
  goes to the users who approve requests. Cleared when the request is resumed.
Everything else of the reminders feature (thresholds in system_settings, notifications) needs no schema change.

Revision ID: 0011
Revises: 0010
"""
import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("scenario_requests", sa.Column("review_date", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("scenario_requests", "review_date")
