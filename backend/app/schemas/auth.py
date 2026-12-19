from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class RecoverIn(BaseModel):
    username: str = Field(min_length=1, max_length=60)
    code: str = Field(min_length=1, max_length=64)
    new_password: str = Field(min_length=1, max_length=128)


class RecoveryCodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=64)


class RoleBrief(BaseModel):
    code: str
    name_ar: str
    name_en: str | None = None


class LanguageIn(BaseModel):
    language: Literal["ar", "en"]


class MeOut(BaseModel):
    id: UUID
    username: str
    full_name: str
    email: str | None
    job_title: str | None
    department_name: str | None
    roles: list[RoleBrief]
    permissions: list[str]
    must_change_password: bool
    last_login_at: datetime | None
    session_idle_minutes: int
    csrf_token: str
    preferred_language: str = "ar"
