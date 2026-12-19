"""Scenario lifecycle (release 2.0.0, batch 1): design request & study tab, append-only stage history.

- scenario_requests: 1:1 with scenarios (PK = scenario_id). Request data, initial study, feasibility and the
  request decision (approve / reject / defer) with separation-of-duties flags.
- scenario_stage_history: append-only, one row per lifecycle transition (like workflow_history).
Constraint and index names are explicit and <= 30 characters (Oracle portability).
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.models.base import AuditMixin, Base, UUIDPrimaryKey, utcnow
from app.models.scenario import LIFECYCLE_STAGES

FEASIBILITY = ("feasible", "not_feasible", "conditional")
DECISIONS = ("approved", "rejected", "deferred")
STAGE_ACTIONS = ("create", "start_study", "approve", "reject", "defer", "resume", "cancel", "override",
                 "migrate", "status_sync", "dev_start", "acceptance", "accept_fail", "handover",  # 2.0.0-b2
                 "back", "advance")  # 2.1.0
_STAGES_SQL = ",".join(f"'{x}'" for x in LIFECYCLE_STAGES)


def _in(col: str, values) -> str:
    return f"{col} IN ({','.join(repr(v) for v in values)})"


class ScenarioRequest(AuditMixin, Base):
    """Tab "Request & Study" (الطلب والدراسة)."""

    __tablename__ = "scenario_requests"
    __table_args__ = (
        CheckConstraint(_in("feasibility", FEASIBILITY), name=conv("ck_scen_req_feasibility")),
        CheckConstraint(_in("decision", DECISIONS), name=conv("ck_scen_req_decision")),
        CheckConstraint(_in("sod_mode", ("off", "warn", "enforce")), name=conv("ck_scen_req_sod_mode")),
        Index("ix_scen_req_decided_by", "decided_by"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("scenarios.id", name=conv("fk_scen_req_scenario")), primary_key=True)
    request_date: Mapped[date | None] = mapped_column(Date)
    request_ref_no: Mapped[str | None] = mapped_column(String(100))
    requester_name: Mapped[str | None] = mapped_column(String(150))
    requester_contact: Mapped[str | None] = mapped_column(String(200))
    desired_date: Mapped[date | None] = mapped_column(Date)
    idea_summary: Mapped[str | None] = mapped_column(Text)
    initial_study: Mapped[str | None] = mapped_column(Text)
    study_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", name=conv("fk_scen_req_study_by")))
    study_date: Mapped[date | None] = mapped_column(Date)
    feasibility: Mapped[str | None] = mapped_column(String(15))
    est_duration_days: Mapped[int | None] = mapped_column(Integer)
    est_effort_days: Mapped[float | None] = mapped_column(Numeric(7, 1))
    resources: Mapped[str | None] = mapped_column(Text)
    risks: Mapped[str | None] = mapped_column(Text)
    # 2.1.0: technical requirements + the programmers' technical opinion (entered by the owner after meeting them)
    tech_requirements: Mapped[str | None] = mapped_column(Text)
    tech_attendees: Mapped[str | None] = mapped_column(String(500))
    tech_tools: Mapped[str | None] = mapped_column(Text)
    tech_approach: Mapped[str | None] = mapped_column(Text)
    decision: Mapped[str | None] = mapped_column(String(10))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", name=conv("fk_scen_req_decided_by")))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    self_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    self_approval_reason: Mapped[str | None] = mapped_column(Text)
    sod_mode: Mapped[str | None] = mapped_column(String(10))
    review_date: Mapped[date | None] = mapped_column(Date)  # 2.0.0 reminders: review date of a deferral (0011)


class ScenarioStageHistory(UUIDPrimaryKey, Base):
    """Append-only lifecycle trail: never updated or deleted by the application."""

    __tablename__ = "scenario_stage_history"
    __table_args__ = (
        CheckConstraint(f"to_stage IN ({_STAGES_SQL})", name=conv("ck_stage_hist_to")),
        CheckConstraint(_in("action", STAGE_ACTIONS), name=conv("ck_stage_hist_action")),
        Index("ix_stage_hist_scenario", "scenario_id", "occurred_at"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("scenarios.id", name=conv("fk_stage_hist_scenario")), nullable=False)
    from_stage: Mapped[str | None] = mapped_column(String(25))
    to_stage: Mapped[str] = mapped_column(String(25), nullable=False)
    action: Mapped[str] = mapped_column(String(12), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", name=conv("fk_stage_hist_user")))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
