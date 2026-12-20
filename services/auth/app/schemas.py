from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from .passwords import is_strong

ROLE_NAMES = ("admin", "manager", "technician", "employee")


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    role_label: str
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None


class MeOut(UserOut):
    permissions: list[str]


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: MeOut


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class LogoutIn(BaseModel):
    refresh_token: Optional[str] = Field(default=None, min_length=20, max_length=200)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pwd(cls, v: str) -> str:
        if not is_strong(v):
            raise ValueError("8 caractères minimum avec majuscule, minuscule et chiffre")
        return v


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    role: str
    password: str

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        if v not in ROLE_NAMES:
            raise ValueError(f"Rôle inconnu, valeurs possibles : {', '.join(ROLE_NAMES)}")
        return v

    @field_validator("password")
    @classmethod
    def _pwd(cls, v: str) -> str:
        if not is_strong(v):
            raise ValueError("8 caractères minimum avec majuscule, minuscule et chiffre")
        return v


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None

    @field_validator("role")
    @classmethod
    def _role(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ROLE_NAMES:
            raise ValueError(f"Rôle inconnu, valeurs possibles : {', '.join(ROLE_NAMES)}")
        return v

    @field_validator("password")
    @classmethod
    def _pwd(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not is_strong(v):
            raise ValueError("8 caractères minimum avec majuscule, minuscule et chiffre")
        return v


class RoleOut(BaseModel):
    id: int
    name: str
    label: str
    description: str
    permissions: list[str]
    user_count: int


class RolePermissionsIn(BaseModel):
    permissions: list[str]


class PermissionOut(BaseModel):
    code: str
    description: str


class DirectoryEntry(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
