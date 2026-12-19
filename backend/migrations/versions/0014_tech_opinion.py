"""Release 2.1.0: technical requirements and the programmers' technical opinion on the request study.

Adds nullable columns to scenario_requests, and turns separation of duties from the old default "warn" to "off"
(MIHWAR is used by one person). Also allows the stage-history actions "back" and "advance" (one step back / forward). The downgrade removes
those history rows and drops the columns.

Revision ID: 0014
Revises: 0013
"""
import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

OLD_ACTIONS = ("create", "start_study", "approve", "reject", "defer", "resume", "cancel", "override", "migrate",
               "status_sync", "dev_start", "acceptance", "accept_fail", "handover")
NEW_ACTIONS = OLD_ACTIONS + ("back", "advance")


def _in(col, values):
    return f"{col} IN ({','.join(repr(v) for v in values)})"


COLS = (("tech_requirements", sa.Text()), ("tech_attendees", sa.String(500)), ("tech_tools", sa.Text()),
        ("tech_approach", sa.Text()))


def upgrade() -> None:
    for name, typ in COLS:
        op.add_column("scenario_requests", sa.Column(name, typ, nullable=True))
    # personal use: separation of duties off unless the owner had chosen "enforce" (warn was only the old default)
    # one step back / forward on design-request cards
    op.drop_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", type_="check")
    op.create_check_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", _in("action", NEW_ACTIONS))
    op.execute("UPDATE system_settings SET value = 'off' WHERE key = 'sod_request_approval' AND value = 'warn'")


def downgrade() -> None:
    op.execute("DELETE FROM scenario_stage_history WHERE action IN ('back','advance')")
    op.drop_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", type_="check")
    op.create_check_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", _in("action", OLD_ACTIONS))
    for name, _ in reversed(COLS):
        op.drop_column("scenario_requests", name)
