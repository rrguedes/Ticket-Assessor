"""Draft requirements, separate from approved Azure DevOps work items."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.artifact import ArtifactMetadata

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Method = Literal["Teste", "Análise", "Inspeção", "Demonstração"]


class RequirementDraft(BaseModel, extra="forbid"):
    title: Text
    statement: Text
    category: Literal["Funcional", "Não funcional"]
    safety: Literal["Sim", "Não", "A confirmar"]
    safety_rationale: Text
    safety_evidence: Text | None
    rationale: Text
    ticket_source: Literal["title", "description", "acceptance_criteria", "repro_steps",
                           "fix_description", "root_cause_description", "comments"]
    source_ids: list[Text]
    parent: Text | None
    allocation: Text | None
    modes: list[Text]
    business_rules: list[Text]
    verification_methods: list[Method] = Field(min_length=1)
    verification_strategy: Text
    acceptance_criteria: list[Text] = Field(min_length=1)
    verification_organization: Text | None
    owner: Text | None
    priority: Text | None
    criticality: Text | None
    implementation_risk: Text | None


class RequirementCandidates(BaseModel, extra="forbid"):
    requirements: list[RequirementDraft] = Field(max_length=3)
    clarification_questions: list[Text]

    def unique_requirements(self) -> list[RequirementDraft] | None:
        """Return None if matching statements disagree on any other field."""
        unique: dict[str, RequirementDraft] = {}
        for item in self.requirements:
            first = unique.setdefault(item.statement.casefold(), item)
            if first != item and first != item.model_copy(update={"statement": first.statement}):
                return None
        return list(unique.values())


class RequirementSet(RequirementCandidates):
    @model_validator(mode="after")
    def check_set(self):
        statements = {item.statement.casefold() for item in self.requirements}
        if len(statements) != len(self.requirements):
            raise ValueError("Requisitos repetidos.")
        if not statements and not self.clarification_questions:
            raise ValueError("Identifique a informação que falta para redigir o requisito.")
        return self


class RequirementContext(BaseModel):
    vocabulary: str = ""
    coverage_notes: list[str] = []
    sources: dict[str, str]


class RequirementReviewInput(BaseModel):
    context: RequirementContext
    draft: RequirementSet


class RequirementProposal(RequirementDraft):
    identifier: str
    author: str = "Ticket Assessor · IA"
    verification_status: str = "Pendente"
    validation_status: str = "Pendente"


class RequirementReport(BaseModel):
    artifact: ArtifactMetadata | None = None
    ticket_id: str
    requirements: list[RequirementProposal]
    clarification_questions: list[str]
