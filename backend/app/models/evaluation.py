"""Current-state evaluation, gaps, improvement opportunities and final recommendations (phase 4).

Criteria and weights are versioned as numbered *sets*: every administrator change creates a new
`evaluation_criteria_sets` row and one `evaluation_criteria_versions` row per active criterion.
Version rows are never updated, and each evaluation score points at the version row it was given
under, so editing criteria or weights never changes earlier evaluations (approved or draft).

An evaluation is a draft until approved; an approved evaluation is read-only. A new evaluation
starts from the current criteria set and may copy the previous approved scores. `is_current`
marks the latest approved evaluation of a scenario (used for review-date reminders and reports).
"""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, SmallInteger, String, Text,
    UniqueConstraint, Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditMixin, Base, UUIDPrimaryKey, utcnow



class EvaluationCriterion(UUIDPrimaryKey, AuditMixin, Base):
    """Stable identity of a criterion; its wording and weight live in versioned rows."""
    __tablename__ = "evaluation_criteria"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class EvaluationCriteriaSet(Base):
    __tablename__ = "evaluation_criteria_sets"

    set_no: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))


class EvaluationCriterionVersion(UUIDPrimaryKey, Base):
    __tablename__ = "evaluation_criteria_versions"
    __table_args__ = (
        UniqueConstraint("criterion_id", "set_no"),
        CheckConstraint("weight BETWEEN 1 AND 100", name="weight"),
        Index("ix_eval_crit_versions_set", "set_no"),
    )

    criterion_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("evaluation_criteria.id"), nullable=False)
    set_no: Mapped[int] = mapped_column(Integer, ForeignKey("evaluation_criteria_sets.set_no"), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    weight: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ScenarioEvaluation(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_evaluations"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved')", name="status"),
        Index("ix_scenario_evaluations_scen", "scenario_id", "status"),
    )

    evaluation_no: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    set_no: Mapped[int] = mapped_column(Integer, ForeignKey("evaluation_criteria_sets.set_no"), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="draft")
    summary: Mapped[str | None] = mapped_column(Text)
    result_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    result_pct: Mapped[int | None] = mapped_column(Integer)
    coverage_pct: Mapped[int | None] = mapped_column(Integer)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    next_review_date: Mapped[date | None] = mapped_column(Date)
    review_soon_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_over_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class EvaluationScore(UUIDPrimaryKey, Base):
    __tablename__ = "evaluation_scores"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "criterion_version_id"),
        CheckConstraint("state IN ('scored','not_evaluated','not_applicable')", name="state"),
        CheckConstraint("(state = 'scored' AND score BETWEEN 1 AND 5) OR (state <> 'scored' AND score IS NULL)",
                        name="score"),
    )

    evaluation_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenario_evaluations.id"), nullable=False)
    criterion_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("evaluation_criteria_versions.id"), nullable=False)
    state: Mapped[str] = mapped_column(String(15), nullable=False, default="not_evaluated")
    score: Mapped[int | None] = mapped_column(SmallInteger)
    justification: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[str | None] = mapped_column(Text)
    evaluated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ScenarioGap(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_gaps"
    __table_args__ = (
        CheckConstraint("severity IN ('critical','high','medium','low')", name="severity"),
        Index("ix_scenario_gaps_scenario_id", "scenario_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    gap_type_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("reference_data.id"), nullable=False)
    criterion_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("evaluation_criteria.id"))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cause: Mapped[str | None] = mapped_column(Text)
    impact: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ImprovementOpportunity(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "improvement_opportunities"
    __table_args__ = (
        CheckConstraint("status IN ('proposed','approved','in_progress','completed','deferred','cancelled')",
                        name="status"),
        Index("ix_improvement_opps_scenario", "scenario_id"),
        Index("ix_improvement_opps_status", "status"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    gap_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("scenario_gaps.id"))
    opportunity: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_action: Mapped[str | None] = mapped_column(Text)
    priority_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("reference_data.id"), nullable=False)
    responsible: Mapped[str | None] = mapped_column(String(200))
    target_date: Mapped[date | None] = mapped_column(Date)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    resources: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="proposed")
    outcome: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[str | None] = mapped_column(Text)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("attachments.id"))
    completed_on: Mapped[date | None] = mapped_column(Date)
    urgent_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


RECOMMENDATIONS = ("continue", "update_content", "improve_design", "improve_technical", "redevelop", "merge",
                   "retire", "further_study")


class ScenarioRecommendation(UUIDPrimaryKey, AuditMixin, Base):
    """Final recommendation for a scenario. The current one has archived_at NULL; older ones are history."""
    __tablename__ = "scenario_recommendations"
    __table_args__ = (
        CheckConstraint("recommendation IN (" + ",".join(f"'{r}'" for r in RECOMMENDATIONS) + ")",
                        name="recommendation"),
        Index("ix_scenario_recs_scenario", "scenario_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    recommendation: Mapped[str] = mapped_column(String(20), nullable=False)
    priority_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("reference_data.id"), nullable=False)
    merge_with_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("scenarios.id"))
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
