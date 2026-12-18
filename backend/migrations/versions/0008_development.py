"""Release 2.0.0 batch 2: scenario development (process 2, without SRS).

- scenario_meetings: typed meetings log (open/closed, minutes attachment, replacement record)
- scenario_plans / scenario_plan_phases: project plan = phases only, with phase test results
- scenario_handovers: hand-over to the receiving section
- scenario_versions: scenario version log
- scenario_stage_history: action CHECK extended with dev_start / acceptance / accept_fail / handover
- Back-fill: one 'migration' version row for every scenario whose technical tab records a scenario version.

Portable SQL only; every new name is <= 30 characters.

Revision ID: 0008
Revises: 0007
"""
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OLD_ACTIONS = ("create", "start_study", "approve", "reject", "defer", "resume", "cancel", "override",
               "migrate", "status_sync")
NEW_ACTIONS = OLD_ACTIONS + ("dev_start", "acceptance", "accept_fail", "handover")


def _in(col, values):
    return f"{col} IN ({','.join(repr(v) for v in values)})"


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
        "scenario_meetings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("change_req_id", sa.Uuid(), nullable=True),
        sa.Column("meeting_type", sa.String(length=25), nullable=False),
        sa.Column("meeting_date", sa.Date(), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=True),
        sa.Column("attendees", sa.Text(), nullable=True),
        sa.Column("entity_rep_name", sa.String(length=150), nullable=True),
        sa.Column("entity_rep_role", sa.String(length=150), nullable=True),
        sa.Column("decisions", sa.Text(), nullable=True),
        sa.Column("result", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=10), server_default="open", nullable=False),
        sa.Column("closed_by", sa.Uuid(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("minutes_att_id", sa.Uuid(), nullable=True),
        sa.Column("minutes_sha256", sa.String(length=64), nullable=True),
        sa.Column("replaces_id", sa.Uuid(), nullable=True),
        *_audit("scen_mtg"),
        sa.CheckConstraint(_in("meeting_type", ("request", "developers", "requirements_approval", "acceptance_test",
                                                "other")), name=op.f("ck_scen_mtg_type")),
        sa.CheckConstraint(_in("result", ("accepted", "accepted_with_notes", "rejected")),
                           name=op.f("ck_scen_mtg_result")),
        sa.CheckConstraint(_in("status", ("open", "closed")), name=op.f("ck_scen_mtg_status")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_scen_mtg_scenario")),
        sa.ForeignKeyConstraint(["change_req_id"], ["improvement_opportunities.id"],
                                name=op.f("fk_scen_mtg_change_req")),
        sa.ForeignKeyConstraint(["closed_by"], ["users.id"], name=op.f("fk_scen_mtg_closed_by")),
        sa.ForeignKeyConstraint(["minutes_att_id"], ["attachments.id"], name=op.f("fk_scen_mtg_minutes")),
        sa.ForeignKeyConstraint(["replaces_id"], ["scenario_meetings.id"], name=op.f("fk_scen_mtg_replaces")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_meetings")),
    )
    op.create_index("ix_scen_mtg_scenario", "scenario_meetings", ["scenario_id", "meeting_date"])
    op.create_index("ix_scen_mtg_change_req", "scenario_meetings", ["change_req_id"])

    op.create_table(
        "scenario_plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("change_req_id", sa.Uuid(), nullable=True),
        sa.Column("methodology", sa.String(length=10), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        *_audit("scen_plan"),
        sa.CheckConstraint(_in("methodology", ("agile", "waterfall", "other")), name=op.f("ck_scen_plan_method")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_scen_plan_scenario")),
        sa.ForeignKeyConstraint(["change_req_id"], ["improvement_opportunities.id"],
                                name=op.f("fk_scen_plan_change_req")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_plans")),
    )
    op.create_index("ix_scen_plan_scenario", "scenario_plans", ["scenario_id"])

    op.create_table(
        "scenario_plan_phases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("plan_id", sa.Uuid(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("deliverable", sa.Text(), nullable=True),
        sa.Column("planned_start", sa.Date(), nullable=True),
        sa.Column("planned_end", sa.Date(), nullable=True),
        sa.Column("actual_start", sa.Date(), nullable=True),
        sa.Column("actual_end", sa.Date(), nullable=True),
        sa.Column("responsible_id", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("test_result", sa.String(length=20), nullable=True),
        sa.Column("test_date", sa.Date(), nullable=True),
        sa.Column("tested_by", sa.Uuid(), nullable=True),
        sa.Column("tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("entity_joined", sa.Boolean(), nullable=True),
        sa.Column("test_notes", sa.Text(), nullable=True),
        sa.Column("attachment_id", sa.Uuid(), nullable=True),
        *_audit("plan_phase"),
        sa.CheckConstraint(_in("test_result", ("pass", "pass_with_notes", "fail")), name=op.f("ck_plan_phase_result")),
        sa.ForeignKeyConstraint(["plan_id"], ["scenario_plans.id"], name=op.f("fk_plan_phase_plan")),
        sa.ForeignKeyConstraint(["responsible_id"], ["users.id"], name=op.f("fk_plan_phase_responsible")),
        sa.ForeignKeyConstraint(["tested_by"], ["users.id"], name=op.f("fk_plan_phase_tested_by")),
        sa.ForeignKeyConstraint(["attachment_id"], ["attachments.id"], name=op.f("fk_plan_phase_attachment")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_plan_phases")),
    )
    op.create_index("ix_plan_phase_plan", "scenario_plan_phases", ["plan_id", "sort_order"])

    op.create_table(
        "scenario_handovers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("change_req_id", sa.Uuid(), nullable=True),
        sa.Column("handover_date", sa.Date(), nullable=False),
        sa.Column("receiving_dept_id", sa.Uuid(), nullable=False),
        sa.Column("receiver_name", sa.String(length=150), nullable=False),
        sa.Column("item_package", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("item_op_guide", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("item_trainer_guide", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("item_source_files", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("item_other", sa.String(length=500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("version_label", sa.String(length=50), nullable=False),
        sa.Column("minutes_att_id", sa.Uuid(), nullable=True),
        sa.Column("acceptance_mtg_id", sa.Uuid(), nullable=True),
        sa.Column("override_reason", sa.Text(), nullable=True),
        *_audit("scen_hand"),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_scen_hand_scenario")),
        sa.ForeignKeyConstraint(["change_req_id"], ["improvement_opportunities.id"],
                                name=op.f("fk_scen_hand_change_req")),
        sa.ForeignKeyConstraint(["receiving_dept_id"], ["departments.id"], name=op.f("fk_scen_hand_dept")),
        sa.ForeignKeyConstraint(["minutes_att_id"], ["attachments.id"], name=op.f("fk_scen_hand_minutes")),
        sa.ForeignKeyConstraint(["acceptance_mtg_id"], ["scenario_meetings.id"], name=op.f("fk_scen_hand_acc_mtg")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_handovers")),
    )
    op.create_index("ix_scen_hand_scenario", "scenario_handovers", ["scenario_id"])

    op.create_table(
        "scenario_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("scenario_id", sa.Uuid(), nullable=False),
        sa.Column("version_label", sa.String(length=50), nullable=False),
        sa.Column("released_on", sa.Date(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=10), nullable=False),
        sa.Column("change_req_id", sa.Uuid(), nullable=True),
        sa.Column("handover_id", sa.Uuid(), nullable=True),
        *_audit("scen_ver"),
        sa.CheckConstraint(_in("source", ("handover", "change", "migration")), name=op.f("ck_scen_ver_source")),
        sa.UniqueConstraint("scenario_id", "version_label", name=op.f("uq_scen_ver_label")),
        sa.ForeignKeyConstraint(["scenario_id"], ["scenarios.id"], name=op.f("fk_scen_ver_scenario")),
        sa.ForeignKeyConstraint(["change_req_id"], ["improvement_opportunities.id"],
                                name=op.f("fk_scen_ver_change_req")),
        sa.ForeignKeyConstraint(["handover_id"], ["scenario_handovers.id"], name=op.f("fk_scen_ver_handover")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scenario_versions")),
    )
    op.create_index("ix_scen_ver_change_req", "scenario_versions", ["change_req_id"])

    op.drop_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", type_="check")
    op.create_check_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", _in("action", NEW_ACTIONS))

    # ---- back-fill: the version recorded in the technical tab becomes the first row of the version log
    conn = op.get_bind()
    rows = conn.execute(sa.text(
        "SELECT scenario_id, scenario_version, last_update_date FROM scenario_technical_details "
        "WHERE scenario_version IS NOT NULL AND scenario_version <> ''")).all()
    if rows:
        ver = sa.table("scenario_versions", sa.column("id", sa.Uuid()), sa.column("scenario_id", sa.Uuid()),
                       sa.column("version_label", sa.String()), sa.column("released_on", sa.Date()),
                       sa.column("summary", sa.Text()), sa.column("source", sa.String()),
                       sa.column("created_at", sa.DateTime(timezone=True)),
                       sa.column("updated_at", sa.DateTime(timezone=True)), sa.column("version", sa.Integer()))
        now = datetime.now(timezone.utc)
        op.bulk_insert(ver, [{"id": uuid.uuid4(), "scenario_id": sid, "version_label": label.strip()[:50],
                              "released_on": d, "summary": "ترحيل 2.0.0: الإصدار المسجل في البيانات الفنية",
                              "source": "migration", "created_at": now, "updated_at": now, "version": 1}
                             for sid, label, d in rows if label.strip()])


def downgrade() -> None:
    op.execute("DELETE FROM scenario_stage_history WHERE action IN ('dev_start','acceptance','accept_fail','handover')")
    op.drop_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", type_="check")
    op.create_check_constraint(op.f("ck_stage_hist_action"), "scenario_stage_history", _in("action", OLD_ACTIONS))
    op.drop_index("ix_scen_ver_change_req", table_name="scenario_versions")
    op.drop_table("scenario_versions")
    op.drop_index("ix_scen_hand_scenario", table_name="scenario_handovers")
    op.drop_table("scenario_handovers")
    op.drop_index("ix_plan_phase_plan", table_name="scenario_plan_phases")
    op.drop_table("scenario_plan_phases")
    op.drop_index("ix_scen_plan_scenario", table_name="scenario_plans")
    op.drop_table("scenario_plans")
    op.drop_index("ix_scen_mtg_change_req", table_name="scenario_meetings")
    op.drop_index("ix_scen_mtg_scenario", table_name="scenario_meetings")
    op.drop_table("scenario_meetings")
