"""Input schemas for the "Development" card tab (2.0.0-b2): meetings, project plan, phase tests, handover."""
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.scenarios import Versioned, _In, _limit

MeetingType = Literal["request", "developers", "requirements_approval", "acceptance_test", "other"]


class MeetingIn(_In):
    meeting_type: MeetingType
    meeting_date: date
    subject: str | None = _limit(200)
    attendees: str | None = _limit(5000)
    entity_rep_name: str | None = _limit(150)
    entity_rep_role: str | None = _limit(150)
    decisions: str | None = _limit(20000)
    minutes_att_id: UUID | None = None
    replaces_id: UUID | None = None


class MeetingUpdate(MeetingIn):
    version: int = Field(ge=1)


class MeetingClose(Versioned):
    result: Literal["accepted", "accepted_with_notes", "rejected"] | None = None
    minutes_att_id: UUID | None = None


class PlanIn(Versioned):
    methodology: Literal["agile", "waterfall", "other"] | None = None
    notes: str | None = _limit(10000)


class PhaseIn(_In):
    name: str = Field(min_length=1, max_length=200)
    deliverable: str | None = _limit(5000)
    planned_start: date | None = None
    planned_end: date | None = None
    actual_start: date | None = None
    actual_end: date | None = None
    responsible_id: UUID | None = None
    notes: str | None = _limit(5000)
    attachment_id: UUID | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10000)


class PhaseUpdate(PhaseIn):
    version: int = Field(ge=1)


class PhaseTestIn(Versioned):
    test_result: Literal["pass", "pass_with_notes", "fail"]
    test_date: date | None = None
    entity_joined: bool = False
    test_notes: str | None = _limit(5000)
    attachment_id: UUID | None = None


class HandoverIn(_In):
    handover_date: date
    receiving_dept_id: UUID
    receiver_name: str = Field(min_length=1, max_length=150)
    item_package: bool = False
    item_op_guide: bool = False
    item_trainer_guide: bool = False
    item_source_files: bool = False
    item_other: str | None = _limit(500)
    notes: str | None = _limit(5000)
    version_label: str = Field(default="1.0", min_length=1, max_length=50)
    minutes_att_id: UUID | None = None
    override_reason: str | None = _limit(5000)


class ArchiveIn(Versioned):
    pass
