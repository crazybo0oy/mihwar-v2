from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import ORMModel


class AuditLogOut(ORMModel):
    id: UUID
    occurred_at: datetime
    username: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    entity_label: str | None
    succeeded: bool
    ip_address: str | None
    changes: str | None
    note: str | None


class NotificationOut(ORMModel):
    id: UUID
    type_code: str
    title: str
    body: str | None
    link: str | None
    is_read: bool
    created_at: datetime


class NotificationsOut(BaseModel):
    items: list[NotificationOut]
    unread_count: int


class DepartmentOut(ORMModel):
    id: UUID
    code: str
    name_ar: str
    level_code: str
    parent_id: UUID | None
    is_active: bool


class SystemStatusOut(BaseModel):
    version: str
    environment: str
    database_ok: bool
    database_version: str | None
    server_time: datetime
    display_timezone: str
    users_total: int
    users_active: int
    roles_total: int
    active_sessions: int
    logins_last_7_days: int
    failed_logins_last_7_days: int
    audit_entries_total: int
    migration_revision: str | None
