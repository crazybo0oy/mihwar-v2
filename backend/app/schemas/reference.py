import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

CODE_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,59}$")


class RefItemBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name_ar: str = Field(min_length=1, max_length=200)
    name_en: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    parent_id: UUID | None = None
    sort_order: int = Field(default=0, ge=0, le=100000)


class RefItemCreate(RefItemBase):
    category: str = Field(max_length=50)
    code: str | None = Field(default=None, max_length=60)

    @field_validator("code")
    @classmethod
    def _code(cls, v):
        if v is None or v == "":
            return None
        v = v.lower()
        if not CODE_RE.match(v):
            raise ValueError("الرمز يتكون من أحرف إنجليزية صغيرة وأرقام و _ . -")
        return v


class RefItemUpdate(RefItemBase):
    is_active: bool = True
    version: int = Field(ge=1)


class DepartmentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name_ar: str = Field(min_length=1, max_length=150)
    name_en: str | None = Field(default=None, max_length=150)
    level_code: str = Field(pattern="^(sector|department|section)$")
    parent_id: UUID | None = None


class DepartmentCreate(DepartmentIn):
    code: str | None = Field(default=None, max_length=40)


class DepartmentUpdate(DepartmentIn):
    is_active: bool = True
    version: int = Field(ge=1)
