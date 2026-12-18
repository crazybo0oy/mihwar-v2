"""Release 2.0.0 batch 1: scenario lifecycle (design request process 1).

- scenarios: lifecycle_stage, origin, priority_id (+ CHECK constraints and indexes)
- scenario_requests: "Request & Study" tab (1:1 with scenarios)
- scenario_stage_history: append-only lifecycle trail
- Back-fill: every existing scenario becomes origin='inventory' with a stage mapped from its operational status
  (in_development -> in_development, in_testing -> acceptance, anything else or empty -> in_service), and one
  'migrate' history row. No existing scenario lands in a request stage, so KPI values do not change.

Portable SQL only (no PG-only functions); every new name is <= 30 characters.

Revision ID: 0007
Revises: 0006
"""
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

STAGES = ("new_request", "under_study", "approved_for_execution", "in_development", "acceptance",
          "in_service", "rejected", "deferred", "cancelled")
ACTIONS = ("create", "start_study", "approve", "reject", "defer", "resume", "cancel", "override",
           "migrate", "status_sync")


def _in(col, values):
    return f"{col} IN ({','.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.add_column("scenarios", sa.Column("lifecycle_stage", sa.String(length=25), server_default="in_service",
                                         nullable=False))
    op.add_column("scenarios", sa.Column("origin", sa.String(length=10), server_default="inventory", nullable=False))
    op.add_column("scenarios", sa.Column("priority_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f("fk_scenarios_priority_id"), "scenarios", "reference_data", ["priority_id"], ["id"])
    op.create_check_constraint(op.f("ck_scenarios_stage"), "scenarios", _in("lifecycle_stage", STAGES))
    op.create_check_constraint(op.f("ck_scenarios_origin"), "scenarios", "origin IN ('request','inventory')")
    op.create_index("ix_scenarios_stage", "scenarios", ["lifecycle_stage"])
    op.create_index("ix_scenarios_priority", "scenarios", ["priority_id"])

    op.create_table(
        "scenario_requests",
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("request_date", sa.Date(), nullable=True),
        sa.Column("request_ref_no", sa.String(length=100), nullable=True),
        sa.Column("requester_name", sa.String(length=150), nullable=True),
        sa.Column("requester_contact", sa.String(length=200), nullable=True),
        sa.Column("desired_date", sa.Date(), nullable=True),
        sa.Column("idea_summary", sa.Text(), nullable=True),
        sa.Column("initial_study", sa.Text(), nullable=True),
        sa.Column("study_by", sa.Uuid(), nullable=True),
        sa.Column("study_date", sa.Date(), nullable=True),
        sa.Column("feasibility", sa.String(length=15), nullable=True),
        sa.Column("est_duration_days", sa.Integer(), nullable=True),
        sa.Column("est_effort_days", sa.Numeric(precision=7, scale=1), nullable=True),
        sa.Column("resources", sa.Text(), nullable=True),
        sa.Column("risks", sa.Text(), nullable=True),
        sa.Column("decision", sa.String(length=10), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("self_approved", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("self_approval_reason", sa.Text(), nullable=True),
        sa.Column("sod_mode", sa.String(length=10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("archived_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(_in("feasibility", ("feasible", "not_feasible", "conditional")),
                           name=op.f("ck_scen_req_feasibility")),
        sa.CheckConstraint(_in("decision", ("approved", "rejected", "deferred")), name=op.f("ck_scen_req_decision")),
        sa.CheckConstraint(_in("sod_mode", ("off", "warn", "enforce")), name=op.f("ck_scen_req_sod_mode")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_scen_req_scenario")),
        sa.ForeignKeyConstraint(["study_by"], ["users.id"], name=op.f("fk_scen_req_study_by")),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], name=op.f("fk_scen_req_decided_by")),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_scen_req_created_by")),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], name=op.f("fk_scen_req_updated_by")),
        sa.ForeignKeyConstraint(["archived_by"], ["users.id"], name=op.f("fk_scen_req_archived_by")),
        sa.PrimaryKeyConstraint("scenario_id", name=op.f("pk_scenario_requests")),
    )
    op.create_index("ix_scen_req_decided_by", "scenario_requests", ["decided_by"])

    op.create_table(
        "scenario_stage_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("from_stage", sa.String(length=25), nullable=True),
        sa.Column("to_stage", sa.String(length=25), nullable=False),
        sa.Column("action", sa.String(length=12), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(_in("to_stage", STAGES), name=op.f("ck_stage_hist_to")),
        sa.CheckConstraint(_in("action", ACTIONS), name=op.f("ck_stage_hist_action")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_stage_hist_scenario")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_stage_hist_user")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_stage_history")),
    )
    op.create_index("ix_stage_hist_scenario", "scenario_stage_history", ["scenario_id", "occurred_at"])

    # ---- back-fill existing scenarios (portable correlated sub-queries)
    op.execute("UPDATE scenarios SET origin = 'inventory'")
    for code, stage in (("in_development", "in_development"), ("in_testing", "acceptance")):
        op.execute(
            "UPDATE scenarios SET lifecycle_stage = '%s' WHERE operational_status_id IN "
            "(SELECT id FROM reference_data WHERE category = 'operational_status' AND code = '%s')" % (stage, code))
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, lifecycle_stage FROM scenarios")).all()
    if rows:
        hist = sa.table("scenario_stage_history", sa.column("id", sa.Uuid()), sa.column("scenario_id", sa.Uuid()),
                        sa.column("from_stage", sa.String()), sa.column("to_stage", sa.String()),
                        sa.column("action", sa.String()), sa.column("reason", sa.Text()),
                        sa.column("occurred_at", sa.DateTime(timezone=True)))
        now = datetime.now(timezone.utc)
        op.bulk_insert(hist, [{"id": uuid.uuid4(), "scenario_id": sid, "from_stage": None, "to_stage": stage,
                               "action": "migrate", "reason": "ترحيل 2.0.0: سيناريو قائم (حصر)", "occurred_at": now}
                              for sid, stage in rows])


def downgrade() -> None:
    op.drop_index("ix_stage_hist_scenario", table_name="scenario_stage_history")
    op.drop_table("scenario_stage_history")
    op.drop_index("ix_scen_req_decided_by", table_name="scenario_requests")
    op.drop_table("scenario_requests")
    op.drop_index("ix_scenarios_priority", table_name="scenarios")
    op.drop_index("ix_scenarios_stage", table_name="scenarios")
    op.drop_constraint(op.f("ck_scenarios_origin"), "scenarios", type_="check")
    op.drop_constraint(op.f("ck_scenarios_stage"), "scenarios", type_="check")
    op.drop_constraint(op.f("fk_scenarios_priority_id"), "scenarios", type_="foreignkey")
    op.drop_column("scenarios", "priority_id")
    op.drop_column("scenarios", "origin")
    op.drop_column("scenarios", "lifecycle_stage")
