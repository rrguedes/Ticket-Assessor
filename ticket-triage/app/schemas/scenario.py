"""Per-scenario evidence and human reference labels."""

from typing import Literal

from pydantic import BaseModel, Field, PositiveInt, model_validator

from app.schemas.artifact import ArtifactMetadata
from app.schemas.requirement_coverage import RequirementCoverage
from app.schemas.requirement_design import Text
from app.schemas.ticket import TestCaseAnalysis, TestCaseExcerpt

Status = Literal["covered", "partially_covered", "not_covered", "inconclusive"]


class Scenario(BaseModel):
    behavior: Text = Field(max_length=600)
    source: Text = Field(max_length=600)


class ScenarioReference(BaseModel):
    behavior: Text = Field(max_length=600)
    source_number: PositiveInt


class ScenarioReferences(BaseModel):
    scenarios: list[ScenarioReference] = Field(min_length=1, max_length=6)


class ScenarioList(BaseModel):
    scenarios: list[Scenario] = Field(min_length=1, max_length=6)


class TraceLink(BaseModel):
    source_id: int
    target_id: int
    relation: str


class TracePair(BaseModel):
    requirement_id: int
    case_id: int
    formal: bool | None
    inferred: bool


class ScenarioResult(BaseModel):
    pairs: list[TracePair] = []
    scenario: Scenario
    requirements: RequirementCoverage
    cases: list[TestCaseExcerpt]
    tests: TestCaseAnalysis
    test_status: Status
    diagnosis: str
    duration_seconds: float


class ScenarioReport(BaseModel):
    artifact: ArtifactMetadata | None = None
    project: str
    model: str
    embedding_model: str
    prompt_version: str
    results: list[ScenarioResult]
    links: list[TraceLink] | None
    analyzed_at: str


class ScenarioReview(BaseModel, extra="forbid"):
    requirements: Status
    tests: Status
    requirement_ids: list[PositiveInt] = Field(default_factory=list, max_length=50)
    case_ids: list[PositiveInt] = Field(default_factory=list, max_length=50)
    comment: str = Field(default="", max_length=1500)

    @model_validator(mode="after")
    def validate_ids(self):
        for status, ids in [(self.requirements, self.requirement_ids), (self.tests, self.case_ids)]:
            if len(ids) != len(set(ids)) or (ids and status == "not_covered"):
                raise ValueError("Inconsistent reference IDs")
        return self


class ScenarioData(BaseModel):
    report: ScenarioReport | None
    reviews: dict[str, ScenarioReview]
