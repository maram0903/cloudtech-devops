from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class DepartmentIn(BaseModel):
    code: str = Field(min_length=2, max_length=12, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=1000)
    head_name: Optional[str] = Field(default=None, max_length=120)
    location: Optional[str] = Field(default=None, max_length=120)

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=1000)
    head_name: Optional[str] = Field(default=None, max_length=120)
    location: Optional[str] = Field(default=None, max_length=120)
    is_active: Optional[bool] = None


class DepartmentOut(BaseModel):
    id: int
    code: str
    name: str
    description: str
    head_name: Optional[str]
    location: Optional[str]
    is_active: bool
    created_at: datetime


class SettingOut(BaseModel):
    key: str
    value: Any
    label: str
    category: str
    updated_at: datetime
    updated_by: Optional[str]


class SettingIn(BaseModel):
    value: Any


class AuditIn(BaseModel):
    service: str
    actor_id: Optional[int] = None
    actor_email: str = "system"
    action: str
    entity: str
    entity_id: Optional[str] = None
    details: dict = {}
