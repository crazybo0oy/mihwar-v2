"""Input schemas for change & improvement requests (2.0.0-b4, process 3)."""
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.scenarios import Versioned, _In, _limit

Source = Literal["evaluation", "requesting_entity", "internal"]
ChangeType = Literal["bug_fix", "content_update", "design_improvement", "technical_update", "requirements_change",
                     "other"]
Size = Literal["minor", "major"]


class ChangeIn(_In):
    source: Source = "internal"
    requesting_entity_id: UUID | None = None
    change_type: ChangeType
    opportunity: str = Field(min_length=3, max_length=5000, description="Description of the requested change")
    justification: str | None = _limit(5000)
    proposed_action: str | None = _limit(5000)
    priority_id: UUID
    gap_id: UUID | None = None
    responsible: str | None = _limit(200)
    target_date: date | None = None
    attachment_id: UUID | None = None


class ChangeUpdate(ChangeIn):
    version: int = Field(ge=1)


class ChangeStudy(Versioned):
    change_size: Size | None = None
    impact_summary: str | None = _limit(10000)
    impact_objectives: str | None = _limit(5000)
    impact_srs: str | None = _limit(5000)
    impact_storyboard: str | None = _limit(5000)
    impact_devices: str | None = _limit(5000)
    estimated_cost: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    est_duration_days: int | None = Field(default=None, ge=0, le=10000)
    resources: str | None = _limit(5000)


class ChangeAction(Versioned):
    action: Literal["start_study", "approve", "reject", "defer", "resume", "start", "cancel"]
    reason: str | None = _limit(5000)
    priority_id: UUID | None = None
    change_size: Size | None = None
    self_approval_reason: str | None = _limit(2000)


class ChangeHandover(_In):
    handover_date: date
    receiving_dept_id: UUID
    receiver_name: str = Field(min_length=1, max_length=150)
    item_package: bool = False
    item_op_guide: bool = False
    item_trainer_guide: bool = False
    item_source_files: bool = False
    item_other: str | None = _limit(500)
    notes: str | None = _limit(5000)
    minutes_att_id: UUID | None = None


class ChangeClose(Versioned):
    version_label: str = Field(min_length=1, max_length=50)
    released_on: date | None = None
    outcome: str = Field(min_length=3, max_length=5000)
    evidence: str | None = _limit(5000)
    attachment_id: UUID | None = None
    handover: ChangeHandover | None = None


class ChangeFromEvaluation(_In):
    gap_id: UUID | None = None
    recommendation_id: UUID | None = None
    priority_id: UUID | None = None
