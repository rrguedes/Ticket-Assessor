"""Domain vocabulary, source excerpts and editorial decisions."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Definition(BaseModel, extra="forbid", str_strip_whitespace=True):
    full_name: str = Field(default="", max_length=250)
    definition: str = Field(default="", max_length=1500)
    category: str = Field(default="", max_length=100)
    aliases: list[Label] = Field(default_factory=list, max_length=20)
    translations: list[Label] = Field(default_factory=list, max_length=20)
    related: list[Label] = Field(default_factory=list, max_length=20)
    reference: str = Field(default="", max_length=500)


class NewTerm(BaseModel, extra="forbid"):
    term: Term
    scope: Literal["global", "project"] = "project"
    draft: Definition


class Decision(BaseModel, extra="forbid"):
    revision: int = Field(ge=1)
    action: Literal["edit", "approve", "reject", "retire"]
    draft: Definition | None = None

    @model_validator(mode="after")
    def check_draft(self):
        if self.action == "edit" and self.draft is None:
            raise ValueError("Missing draft")
        if self.action == "approve" and (not self.draft or not self.draft.definition):
            raise ValueError("Approval requires a definition")
        return self


class Evidence(BaseModel):
    source: str
    excerpt: str


class Candidate(BaseModel):
    term: Term
    evidence: list[Evidence]
    counts: dict[str, int]
    fingerprint: str


class TermSelection(BaseModel):
    terms: list[Term] = Field(max_length=12)


class Proposal(BaseModel):
    full_name: str
    definition: str
    category: str
    aliases: list[str]
    translations: list[str]
    related: list[str]
    uncertainty: str
    confidence: Literal["low", "medium", "high"]


class Entry(NewTerm):
    id: int
    revision: int
    status: Literal["discovered", "proposed", "approved", "review", "rejected", "obsolete"]
    published: Definition | None
    evidence: list[Evidence]
    counts: dict[str, int]
    confidence: str
    uncertainty: str
    fingerprint: str


class Extraction(BaseModel):
    limit: int = Field(default=5, ge=1, le=20)
    term: Term | None = None
    force: bool = False


class GlossaryPage(BaseModel):
    project: str
    entries: list[Entry]
