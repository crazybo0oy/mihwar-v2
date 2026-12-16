"""Row-level access rules for scenarios (enforced server-side on every request).

- `scenarios.view_all`: every scenario.
- `scenarios.view_assigned` only: scenarios the user is assigned to. Assignments arrive in phase 3;
  until then such users see no scenarios (deny by default, least privilege).
Section editing rights map each card tab to the permissions allowed to edit it.
"""
from sqlalchemy import false, true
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


def visibility_filter(cu: CurrentUser) -> ColumnElement[bool]:
    if cu.has("scenarios.view_all"):
        return true()
    # view_assigned: resolved through assignments in phase 3.
    return false()


def can_view(cu: CurrentUser, scenario) -> bool:
    return cu.has("scenarios.view_all")


def ensure_view(cu: CurrentUser, scenario) -> None:
    if scenario is None or not can_view(cu, scenario):
        # Same answer for "missing" and "not allowed": no information leak.
        raise NotFound("السيناريو غير موجود.")


def can_edit_section(cu: CurrentUser, scenario, section: str) -> bool:
    if scenario.archived_at is not None:
        return False
    return can_view(cu, scenario) and cu.has(*SECTION_PERMS[section])


def ensure_edit_section(cu: CurrentUser, scenario, section: str) -> None:
    ensure_view(cu, scenario)
    if scenario.archived_at is not None:
        raise Forbidden("لا يمكن تعديل سيناريو مؤرشف. استعده أولا.")
    if not cu.has(*SECTION_PERMS[section]):
        raise Forbidden("ليست لديك صلاحية لتعديل هذا القسم.")
