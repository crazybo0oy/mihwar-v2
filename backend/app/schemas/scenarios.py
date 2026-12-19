"""Input schemas for the scenario card. One model per independently-saved tab."""
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Str = Annotated[str | None, Field(default=None)]
Pct = Annotated[Decimal | None, Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)]
Money = Annotated[Decimal | None, Field(default=None, ge=0, max_digits=14, decimal_places=2)]
Count = Annotated[int | None, Field(default=None, ge=0, le=10_000_000)]


def _limit(n: int):
    return Field(default=None, max_length=n)


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def _blank_to_none(cls, data):
        if isinstance(data, dict):
            return {k: (None if isinstance(v, str) and not v.strip() else v) for k, v in data.items()}
        return data


class Versioned(_In):
    version: int = Field(ge=0, description="Current version of the tab (0 when the tab was never saved)")


# ---------------- Tab 1: basic ----------------
class BasicFields(_In):
    name_ar: str = Field(min_length=2, max_length=250)
    name_en: str | None = _limit(250)
    description: str | None = _limit(10000)
    main_category_id: UUID | None = None
    sub_category_id: UUID | None = None
    training_type_id: UUID | None = None
    virtual_type_id: UUID | None = None
    simulation_type_id: UUID | None = None
    operational_status_id: UUID | None = None
    priority_id: UUID | None = None
    created_on: date | None = None
    dev_start_date: date | None = None
    dev_end_date: date | None = None
    first_run_date: date | None = None
    keywords: str | None = _limit(500)
    general_notes: str | None = _limit(10000)

    @model_validator(mode="after")
    def _dates(self):
        if self.dev_start_date and self.dev_end_date and self.dev_end_date < self.dev_start_date:
            raise ValueError("تاريخ الانتهاء من التطوير يسبق تاريخ بدء التطوير")
        return self


class BasicCreate(BasicFields):
    # 2.0.0: adding a card IS the design request (default); "inventory" registers an existing scenario.
    origin: Literal["request", "inventory"] = "request"
    requesting_entity_id: UUID | None = None

    @model_validator(mode="after")
    def _requesting_entity(self):
        if self.origin == "request" and not self.requesting_entity_id:
            raise ValueError("الجهة الطالبة مطلوبة عند تسجيل طلب جديد")
        return self


class RequestIn(Versioned):
    """Tab "Request & Study" (الطلب والدراسة)."""
    request_date: date | None = None
    request_ref_no: str | None = _limit(100)
    requester_name: str | None = _limit(150)
    requester_contact: str | None = _limit(200)
    desired_date: date | None = None
    idea_summary: str | None = _limit(10000)
    initial_study: str | None = _limit(20000)
    study_date: date | None = None
    feasibility: Literal["feasible", "not_feasible", "conditional"] | None = None
    est_duration_days: int | None = Field(default=None, ge=0, le=100000)
    est_effort_days: Decimal | None = Field(default=None, ge=0, max_digits=7, decimal_places=1)
    resources: str | None = _limit(10000)
    risks: str | None = _limit(10000)
    tech_requirements: str | None = _limit(10000)
    tech_attendees: str | None = _limit(500)
    tech_tools: str | None = _limit(10000)
    tech_approach: str | None = _limit(10000)


class StageActionIn(_In):
    action: Literal["start_study", "approve", "reject", "defer", "resume", "cancel", "back", "advance"]
    version: int = Field(ge=0, description="Version of the request tab (0 when never saved)")
    reason: str | None = _limit(5000)
    priority_id: UUID | None = None
    self_approval_reason: str | None = _limit(5000)
    review_date: date | None = None  # defer only: when the deferred request should be reviewed (reminder)


class StageOverrideIn(_In):
    stage: Literal["new_request", "under_study", "approved_for_execution", "in_development", "acceptance",
                   "in_service", "rejected", "deferred", "cancelled"]
    reason: str = Field(min_length=3, max_length=5000)


class SodSettingIn(_In):
    mode: Literal["off", "warn", "enforce"]
    decision_alert_days: int | None = Field(None, ge=1, le=365)  # 2.0.0-b5: request awaiting decision alert
    reminders: dict[str, int] | None = None  # 2.0.0 reminders: {setting key: days}; ranges in services/reminders


class BasicUpdate(BasicFields):
    version: int = Field(ge=1)


# ---------------- Tab 2: administrative ----------------
class AdministrativeIn(Versioned):
    requesting_entity_id: UUID | None = None
    beneficiary_entity_id: UUID | None = None
    sector_id: UUID | None = None
    department_id: UUID | None = None
    section_id: UUID | None = None
    owner_name: str | None = _limit(150)
    responsible_name: str | None = _limit(150)
    project_manager: str | None = _limit(150)
    team_members: str | None = _limit(5000)
    developer_entity: str | None = _limit(200)
    responsible_programmer: str | None = _limit(150)
    subject_expert: str | None = _limit(150)
    development_type: Literal["internal", "external", "joint"] | None = None
    developer_company: str | None = _limit(200)
    contract_no: str | None = _limit(100)
    estimated_cost: Money = None
    actual_cost: Money = None
    funding_source: str | None = _limit(200)
    ip_status: str | None = _limit(200)
    admin_notes: str | None = _limit(10000)


# ---------------- Tab 3: training ----------------
class ObjectiveIn(_In):
    objective_text: str = Field(min_length=2, max_length=2000)
    is_measurable: bool | None = None


class SkillIn(_In):
    skill_id: UUID | None = None
    skill_text: str | None = _limit(250)

    @model_validator(mode="after")
    def _one(self):
        if not self.skill_id and not self.skill_text:
            raise ValueError("اختر مهارة من القائمة أو اكتبها")
        return self


class CourseIn(_In):
    course_id: UUID | None = None
    course_text: str | None = _limit(250)

    @model_validator(mode="after")
    def _one(self):
        if not self.course_id and not self.course_text:
            raise ValueError("اختر دورة من القائمة أو اكتب اسمها")
        return self


class TrainingIn(Versioned):
    training_need: str | None = _limit(10000)
    problem_addressed: str | None = _limit(10000)
    current_performance: str | None = _limit(10000)
    required_performance: str | None = _limit(10000)
    target_group_id: UUID | None = None
    target_job_level: str | None = _limit(150)
    training_program: str | None = _limit(250)
    course_type: str | None = _limit(150)
    knowledge_targeted: str | None = _limit(10000)
    behaviors_targeted: str | None = _limit(10000)
    duration_hours: Decimal | None = Field(default=None, ge=0, le=10000, max_digits=7, decimal_places=2)
    trainees_per_session: Count = None
    prerequisites: str | None = _limit(10000)
    delivery_method: str | None = _limit(200)
    trainer_role: str | None = _limit(10000)
    trainee_role: str | None = _limit(10000)
    has_trainer_guide: bool | None = None
    has_trainee_guide: bool | None = None
    has_approved_reference: bool | None = None
    has_sop: bool | None = None
    training_notes: str | None = _limit(10000)
    objectives: list[ObjectiveIn] = Field(default_factory=list, max_length=100)
    skills: list[SkillIn] = Field(default_factory=list, max_length=100)
    courses: list[CourseIn] = Field(default_factory=list, max_length=100)


# ---------------- Tab 4: design ----------------
class SceneIn(_In):
    """A storyboard scene. `id` keeps the row (and its image link) across saves; fields that are not sent keep
    their stored value (the design tab sends title/description only)."""
    id: UUID | None = None
    title: str = Field(min_length=1, max_length=250)
    description: str | None = _limit(5000)
    interactions: str | None = _limit(5000)
    decision_points: str | None = _limit(5000)
    feedback: str | None = _limit(5000)
    notes: str | None = _limit(5000)
    image_att_id: UUID | None = None


class DesignIn(Versioned):
    has_id_document: bool | None = None
    has_tna_document: bool | None = None
    has_measurable_objectives: bool | None = None
    has_storyboard: bool | None = None
    scenes_count: Count = None
    scenes_description: str | None = _limit(10000)
    interaction_types: str | None = _limit(500)
    interactivity_level: Literal["low", "medium", "high"] | None = None
    has_decision_points: bool | None = None
    has_multiple_paths: bool | None = None
    has_feedback: bool | None = None
    has_scoring: bool | None = None
    has_difficulty_levels: bool | None = None
    allows_retry: bool | None = None
    has_success_criteria: bool | None = None
    users_participated: bool | None = None
    ux_tests_done: bool | None = None
    has_improvement_loop: bool | None = None
    design_notes: str | None = _limit(10000)
    scenes: list[SceneIn] = Field(default_factory=list, max_length=200)


# ---------------- Tab 5: technical ----------------
class DeviceIn(_In):
    device_id: UUID | None = None
    device_text: str | None = _limit(250)
    quantity: Count = None

    @model_validator(mode="after")
    def _one(self):
        if not self.device_id and not self.device_text:
            raise ValueError("اختر جهازا من القائمة أو اكتب اسمه")
        return self


class ScenarioFileIn(_In):
    file_type_id: UUID | None = None
    storage_type: Literal["server", "external_disk", "git", "cloud", "vendor", "other"] | None = None
    location: str | None = _limit(1000)
    file_version: str | None = _limit(50)
    holder: str | None = _limit(200)
    last_backup_date: date | None = None
    notes: str | None = _limit(500)

    @model_validator(mode="after")
    def _one(self):
        if not self.file_type_id:
            raise ValueError("اختر نوع الملف")
        return self


class TechnicalIn(Versioned):
    technology_id: UUID | None = None
    engine_id: UUID | None = None
    programming_language: str | None = _limit(100)
    engine_version: str | None = _limit(50)
    scenario_version: str | None = _limit(50)
    supported_os: str | None = _limit(200)
    required_devices: str | None = _limit(500)
    headset_type: str | None = _limit(200)
    min_specs: str | None = _limit(5000)
    recommended_specs: str | None = _limit(5000)
    devices_available: Count = None
    works_offline: bool | None = None
    needs_network: bool | None = None
    multi_user: bool | None = None
    supports_arabic: bool | None = None
    supports_english: bool | None = None
    has_source_files: bool | None = None
    source_location: str | None = _limit(500)
    has_code_repository: bool | None = None
    has_technical_docs: bool | None = None
    has_operation_manual: bool | None = None
    has_maintenance_manual: bool | None = None
    last_update_date: date | None = None
    last_test_date: date | None = None
    license_status: str | None = _limit(200)
    third_party_dependency: bool | None = None
    internally_modifiable: bool | None = None
    support_status: str | None = _limit(200)
    backup_status: str | None = _limit(200)
    technical_issues: str | None = _limit(10000)
    technical_notes: str | None = _limit(10000)
    devices: list[DeviceIn] = Field(default_factory=list, max_length=100)
    files: list[ScenarioFileIn] = Field(default_factory=list, max_length=50)  # 2.1.0


# ---------------- Tab 6: usage ----------------
class UsageProfileIn(Versioned):
    run_locations: str | None = _limit(500)
    has_run_schedule: bool | None = None
    usage_rate_note: str | None = _limit(300)
    low_usage_reasons: str | None = _limit(10000)
    stop_reasons: str | None = _limit(10000)
    operational_notes: str | None = _limit(10000)


class UsageRecordIn(_In):
    record_type: Literal["monthly", "session"]
    period_start: date
    period_end: date | None = None
    runs_count: Count = None
    sessions_count: Count = None
    trainees_count: Count = None
    trainers_count: Count = None
    training_hours: Decimal | None = Field(default=None, ge=0, le=1_000_000, max_digits=9, decimal_places=2)
    courses_count: Count = None
    location: str | None = _limit(200)
    notes: str | None = _limit(5000)

    @model_validator(mode="after")
    def _period(self):
        if self.period_end is None:
            self.period_end = self.period_start
        if self.period_end < self.period_start:
            raise ValueError("نهاية الفترة تسبق بدايتها")
        values = [self.runs_count, self.sessions_count, self.trainees_count, self.trainers_count,
                  self.training_hours, self.courses_count]
        if all(v is None for v in values):
            raise ValueError("أدخل قيمة واحدة على الأقل من بيانات الاستخدام")
        return self


class UsageRecordUpdate(UsageRecordIn):
    version: int = Field(ge=1)


# ---------------- Tab 7: results & impact ----------------
class ResultsIn(Versioned):
    has_assessment: bool | None = None
    assessment_tool_type: str | None = _limit(200)
    has_pre_test: bool | None = None
    has_post_test: bool | None = None
    assessed_count: Count = None
    pre_test_avg: Pct = None
    post_test_avg: Pct = None
    pass_rate: Pct = None
    objectives_rate: Pct = None
    trainee_satisfaction: Pct = None
    trainer_satisfaction: Pct = None
    beneficiary_satisfaction: Pct = None
    has_transfer_measure: bool | None = None
    field_results: str | None = _limit(10000)
    evidence: str | None = _limit(10000)
    data_source: str | None = _limit(300)
    measurement_period: str | None = _limit(100)
    sample_size: Count = None
    measurement_date: date | None = None
    results_notes: str | None = _limit(10000)

    @model_validator(mode="after")
    def _evidence_required(self):
        measured = [self.pre_test_avg, self.post_test_avg, self.pass_rate, self.objectives_rate,
                    self.trainee_satisfaction, self.trainer_satisfaction, self.beneficiary_satisfaction]
        if any(v is not None for v in measured) and not self.data_source:
            raise ValueError("يجب تحديد مصدر البيانات عند إدخال أي نتيجة مقاسة")
        return self


class ImpactIn(_In):
    record_kind: Literal["output", "outcome", "impact"]
    impact_area: Literal["operational", "institutional", "strategic", "financial_saving", "time_saving", "other"]
    description: str = Field(min_length=3, max_length=5000)
    value_amount: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)
    value_unit: str | None = _limit(50)
    evidence: str = Field(min_length=3, max_length=5000, description="Evidence is mandatory: no unsupported results")
    data_source: str | None = _limit(300)
    measurement_period: str | None = _limit(100)
    sample_size: Count = None
    measurement_date: date | None = None
    notes: str | None = _limit(5000)


class ImpactUpdate(ImpactIn):
    version: int = Field(ge=1)


class VersionOnly(BaseModel):
    version: int = Field(ge=1)


# ---------------- registry list ----------------
class ScenarioListItem(BaseModel):
    id: UUID
    reference_no: str
    name_ar: str
    name_en: str | None
    operational_status: str | None
    operational_status_code: str | None
    main_category: str | None
    technology: str | None
    beneficiary: str | None
    data_status: str
    lifecycle_stage: str
    origin: str
    priority: str | None = None
    priority_code: str | None = None
    requesting: str | None = None
    self_approved: bool = False
    is_demo: bool
    updated_at: str
    archived_at: str | None
    version: int


class ScenarioPage(BaseModel):
    items: list[ScenarioListItem]
    total: int
    page: int
    page_size: int
    dash_title: str | None = None

    @field_validator("items", mode="before")
    @classmethod
    def _ok(cls, v):
        return v
