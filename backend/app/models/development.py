"""Scenario development (release 2.0.0, batch 2 = process 2, without SRS which comes in batch 3).

- scenario_meetings: one typed meetings log per card (request / developers / requirements approval / acceptance
  test / other). A meeting is editable while open; once closed it is locked. Corrections are a new meeting that
  references the original (replaces_id).
- scenario_plans + scenario_plan_phases: the project plan is PHASES only (no detailed tasks), each phase tested
  by the specialist (the requesting entity may take part).
- scenario_handovers: hand-over of the finished scenario to the receiving section (moves it to in_service).
- scenario_versions: scenario version log (handover / change / migration).
change_req_id (nullable) is reserved for batch 4 (change requests = improvement_opportunities).
Constraint and index names are explicit and <= 30 characters (Oracle portability).
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.models.base import AuditMixin, Base, UUIDPrimaryKey

MEETING_TYPES = ("request", "developers", "requirements_approval", "acceptance_test", "other")
MINUTES_REQUIRED = ("requirements_approval", "acceptance_test")  # signed minutes mandatory (owner decision)
ACCEPTANCE_RESULTS = ("accepted", "accepted_with_notes", "rejected")
MEETING_STATUSES = ("open", "closed")
METHODOLOGIES = ("agile", "waterfall", "other")
TEST_RESULTS = ("pass", "pass_with_notes", "fail")
VERSION_SOURCES = ("handover", "change", "migration")


def _in(col: str, values) -> str:
    return f"{col} IN ({','.join(repr(v) for v in values)})"


def _fk(target: str, name: str):
    return ForeignKey(target, name=conv(name))


class ScenarioMeeting(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_meetings"
    __table_args__ = (
        CheckConstraint(_in("meeting_type", MEETING_TYPES), name=conv("ck_scen_mtg_type")),
        CheckConstraint(_in("result", ACCEPTANCE_RESULTS), name=conv("ck_scen_mtg_result")),
        CheckConstraint(_in("status", MEETING_STATUSES), name=conv("ck_scen_mtg_status")),
        Index("ix_scen_mtg_scenario", "scenario_id", "meeting_date"),
        Index("ix_scen_mtg_change_req", "change_req_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenarios.id", "fk_scen_mtg_scenario"), nullable=False)
    change_req_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, _fk("improvement_opportunities.id", "fk_scen_mtg_change_req"))
    meeting_type: Mapped[str] = mapped_column(String(25), nullable=False)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False)
    subject: Mapped[str | None] = mapped_column(String(200))
    attendees: Mapped[str | None] = mapped_column(Text)
    entity_rep_name: Mapped[str | None] = mapped_column(String(150))
    entity_rep_role: Mapped[str | None] = mapped_column(String(150))
    decisions: Mapped[str | None] = mapped_column(Text)
    result: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open", server_default="open")
    closed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_scen_mtg_closed_by"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    minutes_att_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("attachments.id", "fk_scen_mtg_minutes"))
    minutes_sha256: Mapped[str | None] = mapped_column(String(64))
    replaces_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("scenario_meetings.id", "fk_scen_mtg_replaces"))


class ScenarioPlan(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_plans"
    __table_args__ = (
        CheckConstraint(_in("methodology", METHODOLOGIES), name=conv("ck_scen_plan_method")),
        Index("ix_scen_plan_scenario", "scenario_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenarios.id", "fk_scen_plan_scenario"), nullable=False)
    change_req_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, _fk("improvement_opportunities.id", "fk_scen_plan_change_req"))
    methodology: Mapped[str | None] = mapped_column(String(10))
    notes: Mapped[str | None] = mapped_column(Text)


class ScenarioPlanPhase(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_plan_phases"
    __table_args__ = (
        CheckConstraint(_in("test_result", TEST_RESULTS), name=conv("ck_plan_phase_result")),
        Index("ix_plan_phase_plan", "plan_id", "sort_order"),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenario_plans.id", "fk_plan_phase_plan"), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    deliverable: Mapped[str | None] = mapped_column(Text)
    planned_start: Mapped[date | None] = mapped_column(Date)
    planned_end: Mapped[date | None] = mapped_column(Date)
    actual_start: Mapped[date | None] = mapped_column(Date)
    actual_end: Mapped[date | None] = mapped_column(Date)
    responsible_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_plan_phase_responsible"))
    notes: Mapped[str | None] = mapped_column(Text)
    test_result: Mapped[str | None] = mapped_column(String(20))
    test_date: Mapped[date | None] = mapped_column(Date)
    tested_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_plan_phase_tested_by"))
    tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entity_joined: Mapped[bool | None] = mapped_column(Boolean)
    test_notes: Mapped[str | None] = mapped_column(Text)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("attachments.id", "fk_plan_phase_attachment"))


class ScenarioHandover(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_handovers"
    __table_args__ = (Index("ix_scen_hand_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenarios.id", "fk_scen_hand_scenario"), nullable=False)
    change_req_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, _fk("improvement_opportunities.id", "fk_scen_hand_change_req"))
    handover_date: Mapped[date] = mapped_column(Date, nullable=False)
    receiving_dept_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("departments.id", "fk_scen_hand_dept"), nullable=False)
    receiver_name: Mapped[str] = mapped_column(String(150), nullable=False)
    item_package: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    item_op_guide: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    item_trainer_guide: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    item_source_files: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    item_other: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)
    version_label: Mapped[str] = mapped_column(String(50), nullable=False)
    minutes_att_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("attachments.id", "fk_scen_hand_minutes"))
    acceptance_mtg_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, _fk("scenario_meetings.id", "fk_scen_hand_acc_mtg"))
    override_reason: Mapped[str | None] = mapped_column(Text)


class ScenarioVersion(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_versions"
    __table_args__ = (
        CheckConstraint(_in("source", VERSION_SOURCES), name=conv("ck_scen_ver_source")),
        UniqueConstraint("scenario_id", "version_label", name=conv("uq_scen_ver_label")),
        Index("ix_scen_ver_change_req", "change_req_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenarios.id", "fk_scen_ver_scenario"), nullable=False)
    version_label: Mapped[str] = mapped_column(String(50), nullable=False)
    released_on: Mapped[date | None] = mapped_column(Date)
    summary: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(10), nullable=False)
    change_req_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, _fk("improvement_opportunities.id", "fk_scen_ver_change_req"))
    handover_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("scenario_handovers.id", "fk_scen_ver_handover"))
