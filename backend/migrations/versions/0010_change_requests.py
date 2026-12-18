"""Release 2.0.0 batch 4: change & improvement requests (process 3).

- improvement_opportunities keeps its name and becomes "change & improvement requests": CHG-YYYY-NNNN number,
  source, requesting entity, change type, size (minor / major), justification, impact study, decision with
  separation-of-duties flags, closing data (closed version / by / at), link to the evaluation recommendation.
- Status constraint replaced (old name ck_improvement_opportunities_status was 33 characters):
  proposed, under_study, approved, in_progress, completed, deferred, rejected, cancelled.
  Existing statuses keep their value (all six exist in the new set). Downgrade maps under_study -> proposed and
  rejected -> cancelled.
- change_req_history: append-only status trail of each request.
- Back-fill: existing rows get source = 'evaluation', a CHG number by creation year (counter 'change:YYYY',
  demo rows DEMO-CHG / 'demo_change:YYYY') and one 'migrate' history row. change_size stays NULL.

Portable SQL only; every new name is <= 30 characters.

Revision ID: 0010
Revises: 0009
"""
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

T = "improvement_opportunities"
NEW_STATUS = "status IN ('proposed','under_study','approved','in_progress','completed','deferred','rejected','cancelled')"
OLD_STATUS = "status IN ('proposed','approved','in_progress','completed','deferred','cancelled')"
CHECKS = {
    "ck_impr_opp_source": "source IN ('evaluation','requesting_entity','internal')",
    "ck_impr_opp_type": "change_type IN ('bug_fix','content_update','design_improvement','technical_update',"
                        "'requirements_change','other')",
    "ck_impr_opp_size": "change_size IN ('minor','major')",
    "ck_impr_opp_decision": "decision IN ('approved','rejected','deferred')",
}
TEXT_COLS = ("justification", "impact_summary", "impact_objectives", "impact_srs", "impact_storyboard",
             "impact_devices", "decision_reason", "self_appr_reason")
FKS = (("fk_impr_opp_entity", "requesting_entity_id", "reference_data"),
       ("fk_impr_opp_rec", "recommendation_id", "scenario_recommendations"),
       ("fk_impr_opp_study_by", "study_by", "users"),
       ("fk_impr_opp_decided_by", "decided_by", "users"),
       ("fk_impr_opp_closed_by", "closed_by", "users"))


def upgrade() -> None:
    op.add_column(T, sa.Column("request_no", sa.String(20), nullable=True))
    op.add_column(T, sa.Column("source", sa.String(20), nullable=False, server_default="internal"))
    op.add_column(T, sa.Column("change_type", sa.String(25), nullable=True))
    op.add_column(T, sa.Column("change_size", sa.String(10), nullable=True))
    op.add_column(T, sa.Column("est_duration_days", sa.Integer(), nullable=True))
    op.add_column(T, sa.Column("study_date", sa.Date(), nullable=True))
    op.add_column(T, sa.Column("decision", sa.String(10), nullable=True))
    op.add_column(T, sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(T, sa.Column("self_approved", sa.Boolean(), nullable=False, server_default="0"))
    op.add_column(T, sa.Column("sod_mode", sa.String(10), nullable=True))
    op.add_column(T, sa.Column("closed_version", sa.String(50), nullable=True))
    op.add_column(T, sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
    for col in TEXT_COLS:
        op.add_column(T, sa.Column(col, sa.Text(), nullable=True))
    for name, col, target in FKS:
        op.add_column(T, sa.Column(col, sa.Uuid(), nullable=True))
        op.create_foreign_key(op.f(name), T, target, [col], ["id"])
    op.drop_constraint(op.f("ck_improvement_opportunities_status"), T, type_="check")
    op.create_check_constraint(op.f("ck_impr_opp_status"), T, NEW_STATUS)
    for name, cond in CHECKS.items():
        op.create_check_constraint(op.f(name), T, cond)
    op.create_unique_constraint(op.f("uq_impr_opp_request_no"), T, ["request_no"])

    op.create_table(
        "change_req_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("change_req_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.String(12), nullable=True),
        sa.Column("to_status", sa.String(12), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["change_req_id"], [f"{T}.id"], name=op.f("fk_chg_hist_req")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_chg_hist_user")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_change_req_history")),
    )
    op.create_index("ix_chg_hist_req", "change_req_history", ["change_req_id", "occurred_at"])

    # ---- back-fill existing improvement opportunities
    conn = op.get_bind()
    op.execute(f"UPDATE {T} SET source = 'evaluation'")
    rows = conn.execute(sa.text(f"SELECT id, created_at, is_demo, status FROM {T} ORDER BY created_at, id")).all()
    counters: dict[str, int] = {}
    hist = []
    now = datetime.now(timezone.utc)
    for rid, created, demo, status in rows:
        year = created.year
        key = f"{'demo_' if demo else ''}change:{year}"
        counters[key] = counters.get(key, 0) + 1
        no = f"{'DEMO-' if demo else ''}CHG-{year}-{counters[key]:04d}"
        conn.execute(sa.text(f"UPDATE {T} SET request_no = :no WHERE id = :i"), {"no": no, "i": rid})
        hist.append({"id": uuid.uuid4(), "change_req_id": rid, "from_status": None, "to_status": status,
                     "action": "migrate", "reason": "ترحيل 2.0.0-b4: فرصة تحسين قائمة", "occurred_at": now})
    for key, value in counters.items():
        exists = conn.execute(sa.text("SELECT last_value FROM reference_counters WHERE counter_key = :k"),
                              {"k": key}).first()
        if exists is None:
            conn.execute(sa.text("INSERT INTO reference_counters (counter_key, last_value) VALUES (:k, :v)"),
                         {"k": key, "v": value})
        elif exists[0] < value:
            conn.execute(sa.text("UPDATE reference_counters SET last_value = :v WHERE counter_key = :k"),
                         {"k": key, "v": value})
    if hist:
        table = sa.table("change_req_history", sa.column("id", sa.Uuid()), sa.column("change_req_id", sa.Uuid()),
                         sa.column("from_status", sa.String()), sa.column("to_status", sa.String()),
                         sa.column("action", sa.String()), sa.column("reason", sa.Text()),
                         sa.column("occurred_at", sa.DateTime(timezone=True)))
        op.bulk_insert(table, hist)


def downgrade() -> None:
    op.drop_index("ix_chg_hist_req", table_name="change_req_history")
    op.drop_table("change_req_history")
    op.execute(f"UPDATE {T} SET status = 'proposed' WHERE status = 'under_study'")
    op.execute(f"UPDATE {T} SET status = 'cancelled' WHERE status = 'rejected'")
    op.drop_constraint(op.f("uq_impr_opp_request_no"), T, type_="unique")
    for name in CHECKS:
        op.drop_constraint(op.f(name), T, type_="check")
    op.drop_constraint(op.f("ck_impr_opp_status"), T, type_="check")
    op.create_check_constraint(op.f("ck_improvement_opportunities_status"), T, OLD_STATUS)
    for name, col, _target in FKS:
        op.drop_constraint(op.f(name), T, type_="foreignkey")
        op.drop_column(T, col)
    for col in TEXT_COLS:
        op.drop_column(T, col)
    for col in ("closed_at", "closed_version", "sod_mode", "self_approved", "decided_at", "decision", "study_date",
                "est_duration_days", "change_size", "change_type", "source", "request_no"):
        op.drop_column(T, col)
    op.execute("DELETE FROM reference_counters WHERE counter_key LIKE 'change:%' OR counter_key LIKE 'demo_change:%'")
