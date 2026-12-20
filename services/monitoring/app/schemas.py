from typing import Literal, Optional

from pydantic import BaseModel, Field

ServiceType = Literal["api", "web", "database", "cache", "network", "storage", "queue"]
Env = Literal["production", "staging", "development"]


class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    type: ServiceType
    endpoint: str = Field(min_length=3, max_length=200)
    environment: Env = "production"
    owner_team: Optional[str] = Field(default=None, max_length=80)
    cpu_threshold: int = Field(default=85, ge=10, le=100)
    memory_threshold: int = Field(default=90, ge=10, le=100)
    latency_threshold_ms: int = Field(default=800, gt=0, le=60000)


class ServiceUpdate(BaseModel):
    endpoint: Optional[str] = Field(default=None, min_length=3, max_length=200)
    environment: Optional[Env] = None
    owner_team: Optional[str] = Field(default=None, max_length=80)
    cpu_threshold: Optional[int] = Field(default=None, ge=10, le=100)
    memory_threshold: Optional[int] = Field(default=None, ge=10, le=100)
    latency_threshold_ms: Optional[int] = Field(default=None, gt=0, le=60000)
    is_active: Optional[bool] = None


class MetricIn(BaseModel):
    available: bool = True
    cpu_percent: Optional[float] = Field(default=None, ge=0, le=100)
    memory_percent: Optional[float] = Field(default=None, ge=0, le=100)
    latency_ms: Optional[int] = Field(default=None, ge=0, le=600000)


class AlertUpdate(BaseModel):
    status: Literal["acknowledged", "resolved"]


class SimulateIn(BaseModel):
    scenario: Literal["outage", "latency", "cpu", "recover"] = "outage"
