from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

ProjectStatus = Literal["planned", "active", "on_hold", "completed", "cancelled"]
TaskStatus = Literal["todo", "in_progress", "review", "done"]
Priority = Literal["low", "medium", "high", "critical"]


class ProjectIn(BaseModel):
    code: str = Field(min_length=2, max_length=16, pattern=r"^[A-Za-z0-9-]+$")
    name: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=4000)
    status: ProjectStatus = "planned"
    priority: Priority = "medium"
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    department_id: Optional[int] = None

    @model_validator(mode="after")
    def _dates(self):
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValueError("L'échéance doit être postérieure à la date de début")
        self.code = self.code.upper()
        return self


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=120)
    description: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[ProjectStatus] = None
    priority: Optional[Priority] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    department_id: Optional[int] = None


class TaskIn(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(default="", max_length=4000)
    status: TaskStatus = "todo"
    priority: Priority = "medium"
    due_date: Optional[date] = None
    estimate_hours: Optional[float] = Field(default=None, ge=0, le=1000)
    assignee_employee_id: Optional[int] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    description: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[TaskStatus] = None
    priority: Optional[Priority] = None
    due_date: Optional[date] = None
    estimate_hours: Optional[float] = Field(default=None, ge=0, le=1000)
    assignee_employee_id: Optional[int] = None


class MemberIn(BaseModel):
    employee_id: int
    role: str = Field(default="Contributeur", min_length=2, max_length=60)
    allocation: int = Field(default=100, ge=5, le=100)


class TaskOut(BaseModel):
    id: int
    project_id: int
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    title: str
    description: str
    status: str
    priority: str
    due_date: Optional[date]
    estimate_hours: Optional[float]
    assignee_employee_id: Optional[int]
    assignee_user_id: Optional[int]
    assignee_name: Optional[str]
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime]
