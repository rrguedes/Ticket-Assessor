"""
Pydantic request/response schemas.
Single Responsibility: Only describes data shapes for the API layer.
"""

from __future__ import annotations

from datetime import datetime

from app.schemas.artifact import ArtifactMetadata
from app.schemas.requirement_coverage import RequirementCoverage
from typing import Literal

from pydantic import AliasChoices, AliasPath, BaseModel, Field, create_model, model_validator

# ── Inbound ──────────────────────────────────────────────────────────────────


class EvaluateTicketRequest(BaseModel):
    incremental: bool = False
    ticket_id: str = Field(
        ..., description="Azure DevOps work item ID", examples=["12345"]
    )
    check_requirements: bool = False
    check_documents: bool = Field(
        default=False,
        description="Consultar os documentos de requisitos de modos de operação",
    )
    check_test_cases: bool = Field(
        default=False,
        description="Consultar casos de teste relevantes para o cenário do ticket",
    )
    check_existing_defects: bool = Field(
        default=False,
        description="Consultar defeitos existentes semelhantes ao work item",
    )


# ── Domain objects (internal) ─────────────────────────────────────────────────


class TicketData(BaseModel):
    """Raw ticket data fetched from Azure DevOps."""

    reporting: dict | None = None

    project: str | None = None

    ticket_id: str
    title: str
    description: str | None = None
    acceptance_criteria: str | None = None
    ticket_type: str | None = None
    state: str | None = None
    priority: str | None = None
    assigned_to: str | None = None
    tags: str | None = None
    story_points: float | None = None
    repro_steps: str | None = None
    fix_description: str | None = None
    root_cause_description: str | None = None
    revision: int | None = None
    cache_hit: bool | None = Field(default=None, exclude=True)
    description_images: list[str] = Field(default_factory=list, exclude=True, repr=False)
    comments: list[str] = Field(
        default_factory=list,
        description="Comments associated with the ticket",
    )


class LegacyQualityEvidence(BaseModel, extra="forbid", str_strip_whitespace=True):
    problem: str | None
    actual: str | None
    expected: str | None
    condition: str | None
    observable: str | None
    operation: str | None
    impact: str | None
    component: str | None
    environment: str | None
    evidence: str | None
    critical: bool


class QualityFinding(BaseModel, extra="forbid", str_strip_whitespace=True):
    status: Literal["present", "partial", "absent"]
    evidence: str | None

    @model_validator(mode="after")
    def check_status(self):
        if self.status == "absent":
            if self.evidence is not None:
                raise ValueError("Ausência requer evidência nula.")
            return self
        text = (self.evidence or "").casefold()
        if not text or text.startswith(("n/a", "não informado", "não documentado", "ausente", "nenhum", "null")):
            raise ValueError("A classificação precisa de evidência concreta.")
        if self.status == "present" and text.startswith(("ambígu", "vago", "vaga:", "parcial", "incerto")):
            raise ValueError("Evidência ambígua não permite pontuação integral.")
        return self


class QualityEvidence(BaseModel, extra="forbid"):
    problem: QualityFinding
    actual: QualityFinding
    expected: QualityFinding
    condition: QualityFinding
    observable: QualityFinding
    operation: QualityFinding
    impact: QualityFinding
    component: QualityFinding
    environment: QualityFinding
    evidence: QualityFinding
    critical: bool


class QualityAssessment(BaseModel, extra="forbid"):
    feedback: str
    findings: QualityEvidence
    strengths: list[str]
    additional_questions: list[str]
    verdict: str


class QualityAudit(BaseModel):
    prompt_version: str
    summary: str
    findings: QualityEvidence | LegacyQualityEvidence
    points: dict[str, float]
    limits: list[str]


class AIEvaluationResult(BaseModel):
    """Structured result returned by the AI evaluator."""

    score: float = Field(
        ...,
        ge=0,
        le=10,
        description="Qualidade do ticket de 0 a 10",
    )
    feedback: str = Field(
        ...,
        description="Feedback resumindo a qualidade do ticket e as principais lacunas",
    )
    strengths: list[str] = Field(
        default_factory=list,
        description="Pontos fortes do ticket",
    )
    additional_questions: list[str] = Field(
        default_factory=list,
        description="Perguntas adicionais para esclarecer lacunas do ticket",
    )
    verdict: str = Field(
        ...,
        description="Veredito final explicando se o ticket pode ser priorizado, estimado, implementado e testado",
    )
    test_case_coverage: str | None = Field(
        default=None,
        description="Conclusão sobre a cobertura do cenário pelos casos de teste consultados",
    )
    model: str | None = None
    quality_audit: QualityAudit | None = None


# ── Outbound ──────────────────────────────────────────────────────────────────


class RequirementExcerpt(BaseModel):
    content: str
    collection: str
    page: int | None = None
    similarity_score: float | None = None


class TestCaseExcerpt(BaseModel):
    case_id: int
    title: str
    products: list[str] = Field(default_factory=list)
    url: str
    content: str
    distance: float | None = None


CoverageLevel = Literal["Total", "Parcial", "Não identificada", "Inconclusiva"]


class TestCaseEvidence(BaseModel, extra="forbid", str_strip_whitespace=True):
    similarity: Literal["Alta", "Média", "Baixa"]
    coverage: CoverageLevel
    justification: str = Field(min_length=1)
    covered_scenarios: list[str]
    coverage_gaps: list[str]


class TestCaseComparison(TestCaseEvidence):
    test_case_id: int


class TestCoverageSummary(BaseModel, extra="forbid", str_strip_whitespace=True):
    overall_coverage: CoverageLevel
    conclusion: str = Field(min_length=1)


def build_test_coverage_schema(keys: list[str]) -> type[TestCoverageSummary]:
    return create_model(
        "CaseCoverageResponse", __base__=TestCoverageSummary,
        **{key: (TestCaseEvidence, ...) for key in keys},
    )


class TestCaseAnalysis(TestCoverageSummary):
    analysis: list[TestCaseComparison]

    @model_validator(mode="after")
    def reconcile_coverage(self):
        """Apply the same evidence checks to new results and saved reports."""
        corrected = False
        for case in self.analysis:
            if case.coverage != "Total":
                continue
            if not any(case.covered_scenarios):
                case.coverage = "Inconclusiva"
                corrected = True
            elif any(case.coverage_gaps):
                case.coverage = "Parcial"
                corrected = True

        levels = {case.coverage for case in self.analysis}
        if "Total" in levels:
            if corrected or self.overall_coverage != "Total":
                self.overall_coverage = "Total"
                self.conclusion = "Ao menos um caso consultado cobre todo o cenário documentado."
        elif self.overall_coverage == "Total" or corrected:
            if "Parcial" in levels:
                self.overall_coverage = "Parcial"
                self.conclusion = (
                    "Há cobertura parcial. Nenhum caso demonstra a verificação "
                    "completa do cenário. Confira as lacunas indicadas em cada caso."
                )
            elif levels == {"Não identificada"}:
                self.overall_coverage = "Não identificada"
                self.conclusion = "Os casos consultados não verificam o cenário do ticket."
            else:
                self.overall_coverage = "Inconclusiva"
                self.conclusion = "Faltam evidências para confirmar a cobertura do cenário."
        return self


class DefectComparison(BaseModel, extra="forbid", str_strip_whitespace=True):
    defect_id: int
    similarity: Literal["Alta", "Média", "Baixa"]
    justification: str = Field(min_length=1)
    differences: str = Field(min_length=1)


class DefectAnalysis(BaseModel, extra="forbid", str_strip_whitespace=True):
    analysis: list[DefectComparison]
    conclusion: str = Field(min_length=1)


class DefectExcerpt(BaseModel):
    defect_id: int
    project: str
    title: str
    ticket_type: str | None = None
    state: str | None = None
    priority: str | None = None
    created_at: str | None = None
    url: str
    content: str
    distance: float | None = None


class EvaluationResponse(BaseModel):
    artifacts: dict[str, ArtifactMetadata] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("artifacts", AliasPath("analysis_metadata", "artifacts")),
    )
    analysis_language: Literal["pt-BR", "en-US"] | None = Field(
        default=None,
        validation_alias=AliasChoices("analysis_language", AliasPath("analysis_metadata", "analysis_language")),
    )
    analysis_metadata: dict | None = None
    id: int
    ticket_id: str
    ticket_title: str | None
    ticket_description: str | None = None
    original_ticket: TicketData | None = None
    duration_seconds: float | None = None
    cache_hit: bool | None = None
    requested_checks: list[str] | None = None
    case_proposals: dict | None = None
    requirement_proposals: dict | None = None
    ticket_type: str | None
    ticket_state: str | None
    score: float
    feedback: str
    strengths: list[str]
    additional_questions: list[str]
    evaluated_at: datetime
    verdict: str
    model: str | None = None
    quality_audit: QualityAudit | None = None
    consulted_requirements: list[RequirementExcerpt] = Field(default_factory=list)
    test_case_coverage: str | None = None
    requirement_coverage: RequirementCoverage | None = None
    test_case_analysis: TestCaseAnalysis | None = None
    consulted_test_cases: list[TestCaseExcerpt] = Field(default_factory=list)
    existing_defect_analysis: str | None = None
    consulted_defects: list[DefectExcerpt] = Field(default_factory=list)

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def align_coverage_text(self):
        if self.test_case_analysis is not None:
            self.test_case_coverage = self.test_case_analysis.conclusion
        return self


class EvaluationListResponse(BaseModel):
    evaluations: list[EvaluationResponse]
    total: int


class EvaluationSummary(BaseModel):
    analysis_language: Literal["pt-BR", "en-US"] | None = None
    id: int
    ticket_id: str
    ticket_title: str | None
    ticket_type: str | None
    score: float
    evaluated_at: datetime
    duration_seconds: float | None
    cache_hit: bool | None
    high_similarity: bool
    coverage_checked: bool
    requested_checks: list[str] | None = None
    has_proposals: bool = False
    has_requirements: bool = False


class WorkspaceOverview(BaseModel):
    model_name: str | None = None
    project: str
    ticket_base: str
    items: list[EvaluationSummary]


class TicketSuggestion(BaseModel):
    ticket_id: str
    ticket_title: str | None


class EvidenceEntry(BaseModel):
    title: str
    content: str
