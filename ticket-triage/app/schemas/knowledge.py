"""Operator settings and durable background work."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator

Source = Literal["requirements", "tests", "defects", "documents", "glossary"]
Mode = Literal["full", "incremental"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]


class SyncRequest(BaseModel, extra="forbid"):
    source: Source | Literal["all"]
    mode: Mode = "incremental"


class KnowledgePolicy(BaseModel, extra="forbid"):
    sources: list[Source] = Field(min_length=1)
    interval_hours: int = Field(default=0, ge=0, le=8760)
    schedule_mode: Mode = "incremental"
    stale_hours: int = Field(default=168, ge=1, le=8760)
    discover_after_sync: bool = False
    plan_id: PositiveInt | None = None
    suites: dict[Name, Name] = Field(default_factory=dict, max_length=50)

    @model_validator(mode="after")
    def validate_sources(self):
        if len(set(self.sources)) != len(self.sources):
            raise ValueError("Duplicate sources")
        if "tests" in self.sources and (not self.plan_id or not self.suites):
            raise ValueError("Configure a plan and at least one suite")
        if len(set(self.suites.values())) != len(self.suites):
            raise ValueError("Duplicate suites")
        return self


class JobView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    mode: Mode
    trigger: str
    status: str
    stage: str
    progress: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    results: dict
    error: str | None


class SourceView(BaseModel):
    source: Source
    count: int | None = None
    synced_at: datetime | None = None
    status: Literal["ready", "missing", "stale", "error", "unknown"] = "missing"
    products: dict[str, int] = Field(default_factory=dict)
    detail: str = ""


class KnowledgeOverview(BaseModel):
    project: str
    policy: KnowledgePolicy
    next_run: datetime | None
    sources: list[SourceView]
