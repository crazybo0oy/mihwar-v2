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
from sqlalchemy.sql.elements import conv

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


CHANGE_STATUSES = ("proposed", "under_study", "approved", "in_progress", "completed", "deferred", "rejected",
                   "cancelled")
CHANGE_SOURCES = ("evaluation", "requesting_entity", "internal")
CHANGE_TYPES = ("bug_fix", "content_update", "design_improvement", "technical_update", "requirements_change",
                "other")
CHANGE_SIZES = ("minor", "major")
CHANGE_DECISIONS = ("approved", "rejected", "deferred")


def _in(col: str, values) -> str:
    return f"{col} IN ({','.join(repr(v) for v in values)})"


class ImprovementOpportunity(UUIDPrimaryKey, AuditMixin, Base):
    """Change & improvement request (2.0.0-b4, process 3). The table keeps its historical name.

    Rows created before 2.0.0-b4 are the old "improvement opportunities": they got source = evaluation and a
    CHG number in migration 0010; change_size stays NULL until studied (NULL = treated as minor when executed).
    """
    __tablename__ = "improvement_opportunities"
    __table_args__ = (
        CheckConstraint(_in("status", CHANGE_STATUSES), name=conv("ck_impr_opp_status")),
        CheckConstraint(_in("source", CHANGE_SOURCES), name=conv("ck_impr_opp_source")),
        CheckConstraint(_in("change_type", CHANGE_TYPES), name=conv("ck_impr_opp_type")),
        CheckConstraint(_in("change_size", CHANGE_SIZES), name=conv("ck_impr_opp_size")),
        CheckConstraint(_in("decision", CHANGE_DECISIONS), name=conv("ck_impr_opp_decision")),
        UniqueConstraint("request_no", name=conv("uq_impr_opp_request_no")),
        Index("ix_improvement_opps_scenario", "scenario_id"),
        Index("ix_improvement_opps_status", "status"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    gap_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("scenario_gaps.id"))
    opportunity: Mapped[str] = mapped_column(Text, nullable=False)  # = request description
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
    # 2.0.0-b4: change & improvement request
    request_no: Mapped[str | None] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="internal", server_default="internal")
    requesting_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("reference_data.id", name=conv("fk_impr_opp_entity")))
    change_type: Mapped[str | None] = mapped_column(String(25))
    change_size: Mapped[str | None] = mapped_column(String(10))
    justification: Mapped[str | None] = mapped_column(Text)
    recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("scenario_recommendations.id", name=conv("fk_impr_opp_rec")))
    # impact study
    impact_summary: Mapped[str | None] = mapped_column(Text)
    impact_objectives: Mapped[str | None] = mapped_column(Text)
    impact_srs: Mapped[str | None] = mapped_column(Text)
    impact_storyboard: Mapped[str | None] = mapped_column(Text)
    impact_devices: Mapped[str | None] = mapped_column(Text)
    est_duration_days: Mapped[int | None] = mapped_column(Integer)
    study_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", name=conv("fk_impr_opp_study_by")))
    study_date: Mapped[date | None] = mapped_column(Date)
    # decision (separation of duties like the design request)
    decision: Mapped[str | None] = mapped_column(String(10))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", name=conv("fk_impr_opp_decided_by")))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    self_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    self_appr_reason: Mapped[str | None] = mapped_column(Text)
    sod_mode: Mapped[str | None] = mapped_column(String(10))
    # closing
    closed_version: Mapped[str | None] = mapped_column(String(50))
    closed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", name=conv("fk_impr_opp_closed_by")))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChangeRequestHistory(UUIDPrimaryKey, Base):
    """Append-only status trail of a change request (never updated or deleted by the application)."""
    __tablename__ = "change_req_history"
    __table_args__ = (Index("ix_chg_hist_req", "change_req_id", "occurred_at"),)

    change_req_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("improvement_opportunities.id", name=conv("fk_chg_hist_req")), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(12))
    to_status: Mapped[str] = mapped_column(String(12), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", name=conv("fk_chg_hist_user")))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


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
