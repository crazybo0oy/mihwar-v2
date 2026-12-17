"""Row-level access rules for scenarios (enforced server-side on every request).

Viewing
- `scenarios.view_all`: every scenario.
- `scenarios.view_assigned`: scenarios where the user holds a non-cancelled assignment, plus (2.0.0) the
  cards the user registered (created_by), so a specialist who registers a request can follow it.
Lifecycle (2.0.0): the "Request & Study" tab and the request decision are governed by `requests.study` /
`requests.approve` in services/lifecycle.py, NOT by the approved-card lock below (data_status is only the
card documentation status).
Editing a card section
- never while the scenario is archived or approved (an approved card must be reopened first);
- `scenarios.edit`: every section;
- otherwise the section's permission (technical / admin-training) AND an active assignment that
  includes the section, and not while the card is waiting for review.
"""
from sqlalchemy import and_, exists, false, or_, select, true
from sqlalchemy.orm import object_session
from sqlalchemy.sql.elements import ColumnElement

from app.core.errors import Forbidden, NotFound
from app.security.deps import CurrentUser

SECTION_PERMS: dict[str, tuple[str, ...]] = {
    "basic": ("scenarios.edit",),
    "administrative": ("scenarios.edit", "scenarios.edit_admin_training"),
    "training": ("scenarios.edit", "scenarios.edit_admin_training"),
    "design": ("scenarios.edit", "scenarios.edit_admin_training"),
    "technical": ("scenarios.edit", "scenarios.edit_technical"),
    "usage": ("scenarios.edit", "scenarios.edit_admin_training"),
    "results": ("scenarios.edit", "scenarios.edit_admin_training"),
}
ACTIVE_ASSIGNMENT = ("new", "in_progress", "submitted", "returned")


def _assignment_exists(cu: CurrentUser, scenario_id_col, statuses=None):
    from app.models.workflow import Assignment
    cond = [Assignment.scenario_id == scenario_id_col, Assignment.assignee_id == cu.id,
            Assignment.archived_at.is_(None)]
    cond.append(Assignment.status.in_(statuses) if statuses else Assignment.status != "cancelled")
    return exists().where(and_(*cond))


def visibility_filter(cu: CurrentUser) -> ColumnElement[bool]:
    from app.models.scenario import Scenario
    if cu.has("scenarios.view_all"):
        return true()
    if cu.has("scenarios.view_assigned"):
        return or_(_assignment_exists(cu, Scenario.id), Scenario.created_by == cu.id)
    return false()


def can_view(cu: CurrentUser, scenario) -> bool:
    if scenario is None:
        return False
    if cu.has("scenarios.view_all"):
        return True
    if not cu.has("scenarios.view_assigned"):
        return False
    if scenario.created_by is not None and scenario.created_by == cu.id:
        return True
    db = object_session(scenario)
    return bool(db.scalar(select(_assignment_exists(cu, scenario.id))))


def ensure_view(cu: CurrentUser, scenario) -> None:
    if scenario is None or not can_view(cu, scenario):
        # Same answer for "missing" and "not allowed": no information leak.
        raise NotFound("السيناريو غير موجود.")


def assigned_sections(cu: CurrentUser, scenario, active_only: bool = True) -> set[str]:
    from app.models.workflow import Assignment, AssignmentSection
    db = object_session(scenario)
    q = (select(AssignmentSection.section_code).join(Assignment, Assignment.id == AssignmentSection.assignment_id)
         .where(Assignment.scenario_id == scenario.id, Assignment.assignee_id == cu.id,
                Assignment.archived_at.is_(None)))
    q = q.where(Assignment.status.in_(ACTIVE_ASSIGNMENT)) if active_only else q.where(Assignment.status != "cancelled")
    return set(db.scalars(q))


def edit_block_reason(cu: CurrentUser, scenario, section: str) -> str | None:
    if scenario.archived_at is not None:
        return "لا يمكن تعديل سيناريو مؤرشف. استعده أولا."
    if scenario.data_status == "approved":
        return "البطاقة معتمدة. يلزم إعادة فتحها قبل التعديل."
    if cu.has("scenarios.edit"):
        return None
    if not cu.has(*SECTION_PERMS[section]):
        return "ليست لديك صلاحية لتعديل هذا القسم."
    if section not in assigned_sections(cu, scenario):
        return "هذا القسم غير مخصص لك في تكليف قائم."
    if scenario.data_status == "pending_review":
        return "البطاقة بانتظار المراجعة ولا يمكن تعديلها حتى تعاد."
    return None


def can_edit_section(cu: CurrentUser, scenario, section: str) -> bool:
    return can_view(cu, scenario) and edit_block_reason(cu, scenario, section) is None


def ensure_edit_section(cu: CurrentUser, scenario, section: str) -> None:
    ensure_view(cu, scenario)
    reason = edit_block_reason(cu, scenario, section)
    if reason:
        raise Forbidden(reason)
