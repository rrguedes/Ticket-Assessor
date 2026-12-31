from datetime import datetime
from typing import Annotated, Literal

from pydantic import AliasChoices, AliasPath, BaseModel, ConfigDict, Field, PositiveInt, model_validator

Action = Literal["pause", "resume", "cancel", "retry"]
TextFilter = Annotated[str, Field(max_length=255)]


class FilterOptions(BaseModel):
    types: dict[str, list[str]]
    areas: list[str]
    iterations: list[str]
    severities: list[str]


class BatchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    area: TextFilter = ""
    iteration: TextFilter = ""
    types: TextFilter = ""
    states: TextFilter = ""
    severity: TextFilter = ""
    assigned_to: TextFilter = ""
    tag: TextFilter = ""
    created_days: PositiveInt | None = Field(None, le=36500)
    changed_days: PositiveInt | None = Field(None, le=36500)
    ids: list[PositiveInt] = Field(default_factory=list, max_length=500)


class BatchTicket(BaseModel):
    revision: int | None = None
    id: int
    title: str
    state: str
    type: str


class BatchChecks(BaseModel):
    check_scenarios: bool = False
    check_requirements: bool = True
    check_test_cases: bool = True
    check_documents: bool = False
    check_existing_defects: bool = False


ExecutionMode = Literal["full", "incremental", "pending", "stale"]


class ExecutionPlan(BaseModel):
    ticket_id: str
    evaluation_id: int | None = None
    status: Literal["pending", "current", "stale"]
    reasons: dict[str, str]
    reuse: list[str]
    execute: bool


class BatchRequest(BaseModel):
    purpose: Literal["evaluation", "production"] = "evaluation"

    @model_validator(mode="after")
    def dependencies(self):
        if self.checks.check_scenarios:
            self.checks.check_requirements = self.checks.check_test_cases = True
        return self

    mode: ExecutionMode = "full"
    ids: list[PositiveInt] = Field(min_length=1, max_length=500)
    checks: BatchChecks = Field(default_factory=BatchChecks)


class BatchResult(BaseModel):
    audit_id: int | None = None
    skipped: bool = False
    reused: bool = False
    retryable: list[str] = []
    evaluation_id: int | None = None
    error: str | None = None


class BatchView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    analysis_language: Literal["pt-BR", "en-US"] | None = Field(
        default=None, validation_alias=AliasChoices("analysis_language", AliasPath("payload", "analysis_language"))
    )
    id: int
    status: str
    payload: BatchRequest
    results: dict[str, BatchResult]
    progress: int
    stage: str
    created_at: datetime
    finished_at: datetime | None
