"""Assignments, data-collection workflow, review comments, approvals, completeness flags.

- An assignment gives one user one or more card sections of one scenario (assignment_sections).
  Several users can be assigned to the same scenario with different sections.
- scenarios.data_status is the data-collection status; it is separate from the operational status.
- workflow_history is append-only: every submit / return / forward / approve / reopen with user, time, comment.
- scenario_field_flags lets users mark a required field "not available" or "not applicable", so
  completeness distinguishes empty, not-available and not-applicable fields.
- section_verifications records that a reviewer verified a section; saving the section clears it.
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditMixin, Base, UUIDPrimaryKey, utcnow

SECTION_CODES = ("basic", "administrative", "training", "design", "technical", "usage", "results", "attachments",
                 "review")
_SECTIONS_SQL = ",".join(f"'{s}'" for s in SECTION_CODES)


class Assignment(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint("priority IN ('urgent','high','medium','low')", name="priority"),
        CheckConstraint("status IN ('new','in_progress','submitted','returned','completed','cancelled')",
                        name="status"),
        Index("ix_assignments_assignee_status", "assignee_id", "status"),
        Index("ix_assignments_scenario_id", "scenario_id"),
    )

    assignment_no: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    assignee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    assigned_on: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="new")
    employee_notes: Mapped[str | None] = mapped_column(Text)
    reviewer_notes: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_soon_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    overdue_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AssignmentSection(UUIDPrimaryKey, Base):
    __tablename__ = "assignment_sections"
    __table_args__ = (
        UniqueConstraint("assignment_id", "section_code"),
        CheckConstraint(f"section_code IN ({_SECTIONS_SQL})", name="section_code"),
    )

    assignment_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("assignments.id"), nullable=False)
    section_code: Mapped[str] = mapped_column(String(20), nullable=False)


class WorkflowHistory(UUIDPrimaryKey, Base):
    __tablename__ = "workflow_history"
    __table_args__ = (
        CheckConstraint("action IN ('submit','return','forward','approve','reopen')", name="action"),
        Index("ix_workflow_history_scenario", "scenario_id", "occurred_at"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    from_status: Mapped[str] = mapped_column(String(20), nullable=False)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    completeness_pct: Mapped[int | None] = mapped_column(Integer)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ReviewComment(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "review_comments"
    __table_args__ = (
        CheckConstraint(f"section_code IS NULL OR section_code IN ({_SECTIONS_SQL})", name="section_code"),
        Index("ix_review_comments_scenario_id", "scenario_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    section_code: Mapped[str | None] = mapped_column(String(20))
    field_name: Mapped[str | None] = mapped_column(String(60))
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))


class Approval(UUIDPrimaryKey, Base):
    __tablename__ = "approvals"
    __table_args__ = (Index("ix_approvals_scenario_id", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    approved_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    completeness_pct: Mapped[int | None] = mapped_column(Integer)
    verification_pct: Mapped[int | None] = mapped_column(Integer)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    revoke_reason: Mapped[str | None] = mapped_column(Text)


class ScenarioFieldFlag(UUIDPrimaryKey, Base):
    __tablename__ = "scenario_field_flags"
    __table_args__ = (
        UniqueConstraint("scenario_id", "section_code", "field_name"),
        CheckConstraint("flag IN ('not_available','not_applicable')", name="flag"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    section_code: Mapped[str] = mapped_column(String(20), nullable=False)
    field_name: Mapped[str] = mapped_column(String(60), nullable=False)
    flag: Mapped[str] = mapped_column(String(15), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    set_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    set_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SectionVerification(Base):
    __tablename__ = "section_verifications"

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), primary_key=True)
    section_code: Mapped[str] = mapped_column(String(20), primary_key=True)
    verified_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
