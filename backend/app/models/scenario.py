"""Scenario registry: core card, one-to-one tab details, child lists, usage, results, attachments.

Design notes
- Each tab of the scenario card is its own table (1:1 with scenarios, PK = scenario_id) so every tab
  is saved independently and has its own optimistic-lock version.
- Reference values are foreign keys to reference_data; options are deactivated, never deleted.
- Yes/No questions are nullable booleans: NULL means "not entered yet".
- Monetary/decimal values use Numeric for exact, Oracle-compatible storage.
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, Uuid,
)
from sqlalchemy import event
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.models.base import AuditMixin, Base, UUIDPrimaryKey, utcnow

DATA_STATUSES = ("not_started", "in_progress", "pending_review", "returned", "approved")
# Lifecycle stage (2.0.0): where the scenario is in its journey. Separate from data_status (card documentation
# status) and from the operational status. See services/lifecycle.py.
LIFECYCLE_STAGES = ("new_request", "under_study", "approved_for_execution", "in_development", "acceptance",
                    "in_service", "rejected", "deferred", "cancelled")
ORIGINS = ("request", "inventory")
_STAGES_SQL = ",".join(f"'{x}'" for x in LIFECYCLE_STAGES)


def ref_fk(nullable: bool = True):
    return mapped_column(Uuid, ForeignKey("reference_data.id"), nullable=nullable)


class ReferenceCounter(Base):
    """Portable replacement for database sequences: one row per counter key (e.g. 'scenario:2026')."""

    __tablename__ = "reference_counters"

    counter_key: Mapped[str] = mapped_column(String(50), primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Scenario(UUIDPrimaryKey, AuditMixin, Base):
    """Tab 1 – basic data, plus registry-level fields."""

    __tablename__ = "scenarios"
    __table_args__ = (
        CheckConstraint(
            "data_status IN ('not_started','in_progress','pending_review','returned','approved')", name="data_status"
        ),
        CheckConstraint(f"lifecycle_stage IN ({_STAGES_SQL})", name="stage"),
        CheckConstraint("origin IN ('request','inventory')", name="origin"),
        Index("ix_scenarios_name_ar", "name_ar"),
        Index("ix_scenarios_stage", "lifecycle_stage"),
        Index("ix_scenarios_priority", "priority_id"),
    )

    reference_no: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name_ar: Mapped[str] = mapped_column(String(250), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(250))
    description: Mapped[str | None] = mapped_column(Text)
    main_category_id: Mapped[uuid.UUID | None] = ref_fk()
    sub_category_id: Mapped[uuid.UUID | None] = ref_fk()
    training_type_id: Mapped[uuid.UUID | None] = ref_fk()
    virtual_type_id: Mapped[uuid.UUID | None] = ref_fk()  # 2.1.0
    simulation_type_id: Mapped[uuid.UUID | None] = ref_fk()
    operational_status_id: Mapped[uuid.UUID | None] = ref_fk()
    created_on: Mapped[date | None] = mapped_column(Date)
    dev_start_date: Mapped[date | None] = mapped_column(Date)
    dev_end_date: Mapped[date | None] = mapped_column(Date)
    first_run_date: Mapped[date | None] = mapped_column(Date)
    keywords: Mapped[str | None] = mapped_column(String(500))
    general_notes: Mapped[str | None] = mapped_column(Text)
    data_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_started")
    # Normalised Arabic/English text for portable LIKE search (maintained by the service layer).
    search_text: Mapped[str | None] = mapped_column(String(2000))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # 2.0.0: lifecycle. Inventory (existing) scenarios default to in_service; requests start at new_request.
    lifecycle_stage: Mapped[str] = mapped_column(String(25), nullable=False, default="in_service",
                                                 server_default="in_service")
    origin: Mapped[str] = mapped_column(String(10), nullable=False, default="inventory", server_default="inventory")
    priority_id: Mapped[uuid.UUID | None] = ref_fk()


class _Detail(AuditMixin):
    """Shared shape of the 1:1 tab tables."""


def _scenario_pk():
    return mapped_column(Uuid, ForeignKey("scenarios.id"), primary_key=True)


class ScenarioAdministrative(_Detail, Base):
    __tablename__ = "scenario_admin_details"
    __table_args__ = (
        CheckConstraint("development_type IN ('internal','external','joint')", name="dev_type"),
    )

    scenario_id: Mapped[uuid.UUID] = _scenario_pk()
    requesting_entity_id: Mapped[uuid.UUID | None] = ref_fk()
    beneficiary_entity_id: Mapped[uuid.UUID | None] = ref_fk()
    sector_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("departments.id"))
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("departments.id"))
    section_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("departments.id"))
    owner_name: Mapped[str | None] = mapped_column(String(150))
    responsible_name: Mapped[str | None] = mapped_column(String(150))
    project_manager: Mapped[str | None] = mapped_column(String(150))
    team_members: Mapped[str | None] = mapped_column(Text)
    developer_entity: Mapped[str | None] = mapped_column(String(200))
    responsible_programmer: Mapped[str | None] = mapped_column(String(150))
    subject_expert: Mapped[str | None] = mapped_column(String(150))
    development_type: Mapped[str | None] = mapped_column(String(20))
    developer_company: Mapped[str | None] = mapped_column(String(200))
    contract_no: Mapped[str | None] = mapped_column(String(100))
    estimated_cost: Mapped[float | None] = mapped_column(Numeric(14, 2))
    actual_cost: Mapped[float | None] = mapped_column(Numeric(14, 2))
    funding_source: Mapped[str | None] = mapped_column(String(200))
    ip_status: Mapped[str | None] = mapped_column(String(200))
    admin_notes: Mapped[str | None] = mapped_column(Text)


class ScenarioTraining(_Detail, Base):
    __tablename__ = "scenario_training_details"

    scenario_id: Mapped[uuid.UUID] = _scenario_pk()
    training_need: Mapped[str | None] = mapped_column(Text)
    problem_addressed: Mapped[str | None] = mapped_column(Text)
    current_performance: Mapped[str | None] = mapped_column(Text)
    required_performance: Mapped[str | None] = mapped_column(Text)
    target_group_id: Mapped[uuid.UUID | None] = ref_fk()
    target_job_level: Mapped[str | None] = mapped_column(String(150))
    training_program: Mapped[str | None] = mapped_column(String(250))
    course_type: Mapped[str | None] = mapped_column(String(150))
    knowledge_targeted: Mapped[str | None] = mapped_column(Text)
    behaviors_targeted: Mapped[str | None] = mapped_column(Text)
    duration_hours: Mapped[float | None] = mapped_column(Numeric(7, 2))
    trainees_per_session: Mapped[int | None] = mapped_column(Integer)
    prerequisites: Mapped[str | None] = mapped_column(Text)
    delivery_method: Mapped[str | None] = mapped_column(String(200))
    trainer_role: Mapped[str | None] = mapped_column(Text)
    trainee_role: Mapped[str | None] = mapped_column(Text)
    has_trainer_guide: Mapped[bool | None] = mapped_column(Boolean)
    has_trainee_guide: Mapped[bool | None] = mapped_column(Boolean)
    has_approved_reference: Mapped[bool | None] = mapped_column(Boolean)
    has_sop: Mapped[bool | None] = mapped_column(Boolean)
    training_notes: Mapped[str | None] = mapped_column(Text)


class ScenarioDesign(_Detail, Base):
    __tablename__ = "scenario_design_details"
    __table_args__ = (
        CheckConstraint("interactivity_level IN ('low','medium','high')", name="interactivity"),
    )

    scenario_id: Mapped[uuid.UUID] = _scenario_pk()
    has_id_document: Mapped[bool | None] = mapped_column(Boolean)
    has_tna_document: Mapped[bool | None] = mapped_column(Boolean)
    has_measurable_objectives: Mapped[bool | None] = mapped_column(Boolean)
    has_storyboard: Mapped[bool | None] = mapped_column(Boolean)
    scenes_count: Mapped[int | None] = mapped_column(Integer)
    scenes_description: Mapped[str | None] = mapped_column(Text)
    interaction_types: Mapped[str | None] = mapped_column(String(500))
    interactivity_level: Mapped[str | None] = mapped_column(String(10))
    has_decision_points: Mapped[bool | None] = mapped_column(Boolean)
    has_multiple_paths: Mapped[bool | None] = mapped_column(Boolean)
    has_feedback: Mapped[bool | None] = mapped_column(Boolean)
    has_scoring: Mapped[bool | None] = mapped_column(Boolean)
    has_difficulty_levels: Mapped[bool | None] = mapped_column(Boolean)
    allows_retry: Mapped[bool | None] = mapped_column(Boolean)
    has_success_criteria: Mapped[bool | None] = mapped_column(Boolean)
    users_participated: Mapped[bool | None] = mapped_column(Boolean)
    ux_tests_done: Mapped[bool | None] = mapped_column(Boolean)
    has_improvement_loop: Mapped[bool | None] = mapped_column(Boolean)
    design_notes: Mapped[str | None] = mapped_column(Text)


class ScenarioTechnical(_Detail, Base):
    __tablename__ = "scenario_technical_details"

    scenario_id: Mapped[uuid.UUID] = _scenario_pk()
    technology_id: Mapped[uuid.UUID | None] = ref_fk()
    engine_id: Mapped[uuid.UUID | None] = ref_fk()
    programming_language: Mapped[str | None] = mapped_column(String(100))
    engine_version: Mapped[str | None] = mapped_column(String(50))
    scenario_version: Mapped[str | None] = mapped_column(String(50))
    supported_os: Mapped[str | None] = mapped_column(String(200))
    required_devices: Mapped[str | None] = mapped_column(String(500))
    headset_type: Mapped[str | None] = mapped_column(String(200))
    min_specs: Mapped[str | None] = mapped_column(Text)
    recommended_specs: Mapped[str | None] = mapped_column(Text)
    devices_available: Mapped[int | None] = mapped_column(Integer)
    works_offline: Mapped[bool | None] = mapped_column(Boolean)
    needs_network: Mapped[bool | None] = mapped_column(Boolean)
    multi_user: Mapped[bool | None] = mapped_column(Boolean)
    supports_arabic: Mapped[bool | None] = mapped_column(Boolean)
    supports_english: Mapped[bool | None] = mapped_column(Boolean)
    has_source_files: Mapped[bool | None] = mapped_column(Boolean)
    source_location: Mapped[str | None] = mapped_column(String(500))
    has_code_repository: Mapped[bool | None] = mapped_column(Boolean)
    has_technical_docs: Mapped[bool | None] = mapped_column(Boolean)
    has_operation_manual: Mapped[bool | None] = mapped_column(Boolean)
    has_maintenance_manual: Mapped[bool | None] = mapped_column(Boolean)
    last_update_date: Mapped[date | None] = mapped_column(Date)
    last_test_date: Mapped[date | None] = mapped_column(Date)
    license_status: Mapped[str | None] = mapped_column(String(200))
    third_party_dependency: Mapped[bool | None] = mapped_column(Boolean)
    internally_modifiable: Mapped[bool | None] = mapped_column(Boolean)
    support_status: Mapped[str | None] = mapped_column(String(200))
    backup_status: Mapped[str | None] = mapped_column(String(200))
    technical_issues: Mapped[str | None] = mapped_column(Text)
    technical_notes: Mapped[str | None] = mapped_column(Text)


class ScenarioUsageProfile(_Detail, Base):
    """Tab 6 – descriptive usage fields. Totals are computed from scenario_usage_records."""

    __tablename__ = "scenario_usage_profiles"

    scenario_id: Mapped[uuid.UUID] = _scenario_pk()
    run_locations: Mapped[str | None] = mapped_column(String(500))
    has_run_schedule: Mapped[bool | None] = mapped_column(Boolean)
    usage_rate_note: Mapped[str | None] = mapped_column(String(300))
    low_usage_reasons: Mapped[str | None] = mapped_column(Text)
    stop_reasons: Mapped[str | None] = mapped_column(Text)
    operational_notes: Mapped[str | None] = mapped_column(Text)


class ScenarioUsageRecord(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "scenario_usage_records"
    __table_args__ = (
        CheckConstraint("record_type IN ('monthly','session')", name="record_type"),
        CheckConstraint("period_end >= period_start", name="period"),
        Index("ix_usage_scenario_period", "scenario_id", "period_start"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    record_type: Mapped[str] = mapped_column(String(10), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    runs_count: Mapped[int | None] = mapped_column(Integer)
    sessions_count: Mapped[int | None] = mapped_column(Integer)
    trainees_count: Mapped[int | None] = mapped_column(Integer)
    trainers_count: Mapped[int | None] = mapped_column(Integer)
    training_hours: Mapped[float | None] = mapped_column(Numeric(9, 2))
    courses_count: Mapped[int | None] = mapped_column(Integer)
    location: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)


class ScenarioResults(_Detail, Base):
    """Tab 7 – training results (measurable change). NULL = not measured, never zero by default."""

    __tablename__ = "scenario_training_results"

    scenario_id: Mapped[uuid.UUID] = _scenario_pk()
    has_assessment: Mapped[bool | None] = mapped_column(Boolean)
    assessment_tool_type: Mapped[str | None] = mapped_column(String(200))
    has_pre_test: Mapped[bool | None] = mapped_column(Boolean)
    has_post_test: Mapped[bool | None] = mapped_column(Boolean)
    assessed_count: Mapped[int | None] = mapped_column(Integer)
    pre_test_avg: Mapped[float | None] = mapped_column(Numeric(5, 2))
    post_test_avg: Mapped[float | None] = mapped_column(Numeric(5, 2))
    pass_rate: Mapped[float | None] = mapped_column(Numeric(5, 2))
    objectives_rate: Mapped[float | None] = mapped_column(Numeric(5, 2))
    trainee_satisfaction: Mapped[float | None] = mapped_column(Numeric(5, 2))
    trainer_satisfaction: Mapped[float | None] = mapped_column(Numeric(5, 2))
    beneficiary_satisfaction: Mapped[float | None] = mapped_column(Numeric(5, 2))
    has_transfer_measure: Mapped[bool | None] = mapped_column(Boolean)
    field_results: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[str | None] = mapped_column(Text)
    data_source: Mapped[str | None] = mapped_column(String(300))
    measurement_period: Mapped[str | None] = mapped_column(String(100))
    sample_size: Mapped[int | None] = mapped_column(Integer)
    measurement_date: Mapped[date | None] = mapped_column(Date)
    results_notes: Mapped[str | None] = mapped_column(Text)


IMPACT_KINDS = ("output", "outcome", "impact")
IMPACT_AREAS = ("operational", "institutional", "strategic", "financial_saving", "time_saving", "other")


class ScenarioImpactRecord(UUIDPrimaryKey, AuditMixin, Base):
    """Outputs / outcomes / impact, kept separate by `record_kind`. Only evidence-backed entries."""

    __tablename__ = "scenario_impact_records"
    __table_args__ = (
        CheckConstraint("record_kind IN ('output','outcome','impact')", name="kind"),
        CheckConstraint(
            "impact_area IN ('operational','institutional','strategic','financial_saving','time_saving','other')",
            name="area",
        ),
        Index("ix_impact_scenario", "scenario_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    record_kind: Mapped[str] = mapped_column(String(10), nullable=False)
    impact_area: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    value_amount: Mapped[float | None] = mapped_column(Numeric(14, 2))
    value_unit: Mapped[str | None] = mapped_column(String(50))
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    data_source: Mapped[str | None] = mapped_column(String(300))
    measurement_period: Mapped[str | None] = mapped_column(String(100))
    sample_size: Mapped[int | None] = mapped_column(Integer)
    measurement_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text)


# ---------------- child lists (replaced as a whole when their tab is saved) ----------------
class _Child(UUIDPrimaryKey):
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ScenarioObjective(_Child, Base):
    __tablename__ = "scenario_objectives"
    __table_args__ = (Index("ix_objectives_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    objective_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_measurable: Mapped[bool | None] = mapped_column(Boolean)


class ScenarioSkill(_Child, Base):
    __tablename__ = "scenario_skills"
    __table_args__ = (Index("ix_skills_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    skill_id: Mapped[uuid.UUID | None] = ref_fk()
    skill_text: Mapped[str | None] = mapped_column(String(250))


class ScenarioCourse(_Child, Base):
    __tablename__ = "scenario_courses"
    __table_args__ = (Index("ix_courses_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    course_id: Mapped[uuid.UUID | None] = ref_fk()
    course_text: Mapped[str | None] = mapped_column(String(250))


class ScenarioScene(_Child, Base):
    __tablename__ = "scenario_scenes"
    __table_args__ = (Index("ix_scenes_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    # 2.0.0-b3 storyboard: the scene list is the working storyboard (rows keep their id across saves)
    interactions: Mapped[str | None] = mapped_column(Text)
    decision_points: Mapped[str | None] = mapped_column(Text)
    feedback: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    image_att_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("attachments.id", name=conv("fk_scene_image")))


class ScenarioDevice(_Child, Base):
    __tablename__ = "scenario_devices"
    __table_args__ = (Index("ix_devices_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    device_id: Mapped[uuid.UUID | None] = ref_fk()
    device_text: Mapped[str | None] = mapped_column(String(250))
    quantity: Mapped[int | None] = mapped_column(Integer)


class ScenarioFile(_Child, Base):
    """2.1.0 (owner's request 2026-12-19): where each kind of scenario file is kept. Files are never uploaded here;
    the programmer writes the place (server folder, disk, Git, vendor...) and the path or link."""
    __tablename__ = "scenario_files"
    __table_args__ = (Index("ix_scenario_files_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    file_type_id: Mapped[uuid.UUID | None] = ref_fk()
    storage_type: Mapped[str | None] = mapped_column(String(30))
    location: Mapped[str | None] = mapped_column(String(1000))
    file_version: Mapped[str | None] = mapped_column(String(50))
    holder: Mapped[str | None] = mapped_column(String(200))
    last_backup_date: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(String(500))


class Attachment(UUIDPrimaryKey, AuditMixin, Base):
    """Uploaded document. Stored outside the web root and served only through the API."""

    __tablename__ = "attachments"
    __table_args__ = (Index("ix_attachments_scenario", "scenario_id"),)

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("scenarios.id"), nullable=False)
    document_type_id: Mapped[uuid.UUID | None] = ref_fk()
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(300), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    extension: Mapped[str] = mapped_column(String(10), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    is_cover: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


# 2.1.0 (owner's choice 2026-12-19): one entity only. The beneficiary always equals the requesting entity, so the
# existing charts, filters and reports that read the beneficiary keep showing the same entity.
@event.listens_for(ScenarioAdministrative, "before_insert")
@event.listens_for(ScenarioAdministrative, "before_update")
def _one_entity(_mapper, _conn, row) -> None:
    if row.requesting_entity_id is not None:
        row.beneficiary_entity_id = row.requesting_entity_id
    elif row.beneficiary_entity_id is not None:
        row.requesting_entity_id = row.beneficiary_entity_id
