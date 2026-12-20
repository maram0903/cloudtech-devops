from typing import Literal, Optional

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high", "critical"]
Status = Literal["open", "in_progress", "resolved", "closed"]


class IncidentIn(BaseModel):
    title: str = Field(min_length=5, max_length=200)
    description: str = Field(default="", max_length=8000)
    severity: Severity = "medium"
    service_name: Optional[str] = Field(default=None, max_length=80)


class IncidentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=5, max_length=200)
    description: Optional[str] = Field(default=None, max_length=8000)
    severity: Optional[Severity] = None


class StatusIn(BaseModel):
    status: Status
    note: Optional[str] = Field(default=None, max_length=2000)


class AssignIn(BaseModel):
    user_id: Optional[int] = None  # None = se l'attribuer à soi-même


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class FromAlertIn(BaseModel):
    alert_id: int
    service_name: str
    service_type: Optional[str] = None
    title: str = Field(max_length=200)
    description: str = ""
    severity: Severity


class SlaRuleIn(BaseModel):
    response_minutes: int = Field(gt=0, le=60 * 24 * 30)
    resolution_minutes: int = Field(gt=0, le=60 * 24 * 90)
