import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,59}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean_optional(v):
    if v is None:
        return None
    v = v.strip()
    return v or None


class UserBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str | None = Field(default=None, max_length=150)
    job_title: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    department_id: UUID | None = None
    is_active: bool = True

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("الاسم قصير جدا")
        return v

    @field_validator("email", "job_title", "phone")
    @classmethod
    def _opt(cls, v):
        return _clean_optional(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        if v and not EMAIL_RE.match(v):
            raise ValueError("البريد الإلكتروني غير صحيح")
        return v


class UserCreate(UserBase):
    username: str = Field(min_length=3, max_length=60)
    password: str = Field(min_length=1, max_length=128)
    role_codes: list[str] = Field(default_factory=list)
    must_change_password: bool = True

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip().lower()
        if not USERNAME_RE.match(v):
            raise ValueError("اسم المستخدم يجب أن يتكون من 3 أحرف إنجليزية صغيرة أو أرقام على الأقل، ويمكن أن يتضمن . _ -")
        return v


class UserUpdate(UserBase):
    version: int
    role_codes: list[str] | None = None


class PasswordReset(BaseModel):
    new_password: str = Field(min_length=1, max_length=128)
    must_change_password: bool = True


class VersionIn(BaseModel):
    version: int


class RoleOut(ORMModel):
    code: str
    name_ar: str


class UserOut(ORMModel):
    id: UUID
    username: str
    full_name: str
    email: str | None
    job_title: str | None
    phone: str | None
    department_id: UUID | None
    department_name: str | None = None
    is_active: bool
    is_demo: bool
    must_change_password: bool
    last_login_at: datetime | None
    locked_until: datetime | None
    roles: list[RoleOut]
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    version: int
