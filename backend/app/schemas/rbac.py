from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import ORMModel


class PermissionOut(ORMModel):
    code: str
    module: str
    name_ar: str


class RoleDetailOut(ORMModel):
    id: UUID
    code: str
    name_ar: str
    name_en: str | None
    description: str | None
    is_system: bool
    permissions: list[str]
    user_count: int
    version: int
    editable: bool


class RolePermissionsUpdate(BaseModel):
    permissions: list[str]
    version: int
