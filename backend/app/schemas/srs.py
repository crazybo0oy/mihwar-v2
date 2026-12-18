"""Input schemas for the requirements document (SRS) and storyboard (2.0.0-b3)."""
from uuid import UUID

from pydantic import Field

from app.schemas.scenarios import SceneIn, Versioned, _In, _limit


class SrsCreate(_In):
    change_summary: str | None = _limit(5000)


class SrsSectionIn(_In):
    section_code: str = Field(min_length=1, max_length=60)
    body: str | None = _limit(100_000)


class SrsUpdate(Versioned):
    change_summary: str | None = _limit(5000)
    sections: list[SrsSectionIn] = Field(default_factory=list, max_length=100)


class SrsApprove(Versioned):
    meeting_id: UUID
    self_approval_reason: str | None = _limit(2000)


class StoryboardIn(Versioned):
    """version = current version of the design tab (the scene list belongs to it)."""
    scenes: list[SceneIn] = Field(default_factory=list, max_length=200)


class SrsDocSettingsIn(_In):
    """2.1.0: texts of the SRS cover and approval page (system_settings group "srs")."""
    srs_org_name: str | None = _limit(200)
    srs_center_name: str | None = _limit(200)
    srs_dept_name: str | None = _limit(200)
    srs_doc_title: str | None = _limit(200)
    srs_approval_text: str | None = _limit(2000)
    srs_signatories: str | None = _limit(600)
    srs_language: str | None = _limit(2)
