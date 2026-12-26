"""Azure DevOps requirement sources and grounded coverage reports."""

from typing import Literal

from pydantic import BaseModel, Field, PositiveInt

from app.schemas.requirement_design import Text


class RequirementSource(BaseModel, extra="forbid"):
    key: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,47}$")
    project: Text
    enabled: bool = True
    root_type: Text
    root_work_item_ids: list[PositiveInt] = []
    requirement_types: list[Text] = Field(min_length=1)
    excluded_states: list[Text] = []
    content_fields: list[Text] = Field(min_length=1)


class RequirementSources(BaseModel, extra="forbid"):
    projects: list[RequirementSource]

    def resolve(self, project: str) -> RequirementSource:
        matches = [s for s in self.projects if s.enabled and
                   project.casefold() in (s.key, s.project.casefold())]
        if len(matches) != 1:
            raise ValueError("Expected one enabled requirement source for this project")
        source = matches[0]
        if sum(s.key == source.key for s in self.projects) != 1:
            raise ValueError("Duplicate requirement source key")
        return source


class RequirementCandidate(BaseModel):
    requirement_id: int
    title: str
    requirement_type: str
    state: str
    revision: int
    project: str
    hierarchy: str
    url: str
    content: str


class RequirementMatch(BaseModel):
    requirement_id: int
    justification: Text


class RequirementEvidence(RequirementMatch):
    evidence: Text


class RequirementGap(BaseModel):
    description: Text
    recommendation: Text


class CoverageDecision(BaseModel):
    status: Literal["covered", "partially_covered", "not_covered", "inconclusive"]
    summary: Text
    requirements: list[RequirementMatch]
    gaps: list[RequirementGap]


class RequirementCoverage(CoverageDecision):
    retryable: bool = Field(default=False, exclude=True)
    requirements: list[RequirementEvidence]
    candidates: list[RequirementCandidate]

    @classmethod
    def inconclusive(cls, reason: str, candidates=None):
        return cls(retryable=True, status="inconclusive", summary=reason, requirements=[], gaps=[],
                   candidates=candidates or [])
