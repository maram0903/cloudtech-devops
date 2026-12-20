from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

Status = Literal["active", "on_leave", "inactive"]


class SkillLevel(BaseModel):
    skill_id: int
    level: int = Field(ge=1, le=5)


class SkillOut(BaseModel):
    id: int
    name: str
    category: str


class EmployeeSkillOut(SkillOut):
    level: int


class EmployeeIn(BaseModel):
    first_name: str = Field(min_length=1, max_length=60)
    last_name: str = Field(min_length=1, max_length=60)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=30, pattern=r"^[+0-9 ().-]{6,30}$")
    job_title: str = Field(min_length=2, max_length=100)
    department_id: Optional[int] = None
    team_id: Optional[int] = None
    hire_date: Optional[date] = None
    status: Status = "active"
    user_id: Optional[int] = None


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=30, pattern=r"^[+0-9 ().-]{6,30}$")
    job_title: Optional[str] = Field(default=None, min_length=2, max_length=100)
    department_id: Optional[int] = None
    team_id: Optional[int] = None
    hire_date: Optional[date] = None
    status: Optional[Status] = None
    user_id: Optional[int] = None


class EmployeeOut(BaseModel):
    id: int
    user_id: Optional[int]
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: Optional[str]
    job_title: str
    department_id: Optional[int]
    team_id: Optional[int]
    team_name: Optional[str]
    hire_date: Optional[date]
    status: str
    created_at: datetime
    skills: list[EmployeeSkillOut] = []


class TeamIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=1000)
    department_id: Optional[int] = None
    lead_employee_id: Optional[int] = None


class TeamOut(BaseModel):
    id: int
    name: str
    description: str
    department_id: Optional[int]
    lead_employee_id: Optional[int]
    lead_name: Optional[str]
    member_count: int


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    category: str = Field(default="technique", max_length=40)
