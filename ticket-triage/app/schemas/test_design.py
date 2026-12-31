"""Manual test proposals and independent review for Azure Test Plans."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationInfo, model_validator

from app.schemas.artifact import ArtifactMetadata
from app.schemas.ticket import TestCaseAnalysis

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DesignContext(BaseModel):
    vocabulary: str = ""
    ticket_id: str
    evidence: dict[str, str]
    requirements: list[str]
    existing_cases: dict[int, str]
    coverage: TestCaseAnalysis | None


class DesignOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ManualStep(DesignOutput):
    test_step: int = Field(ge=1)
    step_action: Text
    step_expected: Text


def agent_schema(output: type[DesignOutput]) -> dict:
    schema = output.model_json_schema()
    step = schema["$defs"]["ManualStep"]
    del step["properties"]["test_step"]
    step["required"].remove("test_step")
    return schema


class ProposedCase(DesignOutput):
    title: Text
    objective: Text
    preconditions: list[Text]
    steps: list[ManualStep] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def number_agent_steps(cls, data, info: ValidationInfo):
        if not (info.context or {}).get("agent_output") or not isinstance(data, dict):
            return data
        steps = data.get("steps")
        if not isinstance(steps, list):
            return data
        return {**data, "steps": [
            {**step, "test_step": index} if isinstance(step, dict) else step
            for index, step in enumerate(steps, 1)
        ]}

    @model_validator(mode="after")
    def check_sequence(self):
        if any(step.test_step != i for i, step in enumerate(self.steps, 1)):
            raise ValueError("Os passos devem ser consecutivos a partir de 1.")
        return self


class CaseProposals(DesignOutput):
    cases: list[ProposedCase] = Field(max_length=3)
    clarification_questions: list[Text]
    rationale: Text

    @model_validator(mode="after")
    def check_titles(self):
        if len({case.title.casefold() for case in self.cases}) != len(self.cases):
            raise ValueError("Títulos duplicados na proposta.")
        return self


class ReviewInput(BaseModel):
    context: DesignContext
    proposals: CaseProposals


class CaseReview(DesignOutput):
    case_number: int = Field(ge=1)
    revised_case: ProposedCase | None


class ReviewReport(DesignOutput):
    reviews: list[CaseReview]


class ReviewedProposals(BaseModel):
    artifact: ArtifactMetadata | None = None
    ticket_id: str
    proposals: CaseProposals
    unreviewed_cases: list[int] = Field(default_factory=list)
