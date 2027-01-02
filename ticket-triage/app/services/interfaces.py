"""
Abstract interfaces for every major capability.

Dependency Inversion Principle: high-level modules depend on these abstractions,
not on concrete implementations.  Liskov Substitution: every concrete class that
implements an interface must be transparently replaceable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator, Awaitable
from typing import Generic, TypeVar

from langchain_core.documents import Document

from app.schemas.knowledge import JobView, KnowledgePolicy, SyncRequest
from app.schemas.glossary import Candidate, Entry
from app.schemas.requirement_coverage import RequirementCandidate, RequirementCoverage
from app.schemas.ticket import (
    AIEvaluationResult,
    DefectExcerpt,
    EvaluationResponse,
    RequirementExcerpt,
    TestCaseAnalysis,
    TestCaseExcerpt,
    TicketData,
)


class TranslationRepositoryInterface(ABC):
    @abstractmethod
    def load(self, evaluation_id: int) -> tuple[EvaluationResponse, dict | None, dict] | None: ...

    @abstractmethod
    def read(self, key: str) -> list[str] | None: ...

    @abstractmethod
    def save(self, key: str, segments: list[str]) -> list[str]: ...


class DefectRepositoryInterface(ABC):
    @abstractmethod
    def get(self, project: str, ticket_id: str) -> TicketData | None: ...

    @abstractmethod
    def save(self, project: str, ticket: TicketData) -> None: ...


class TicketFetcherInterface(ABC):
    """Fetches a single ticket from an external system."""

    @abstractmethod
    async def fetch_ticket(self, ticket_id: str) -> TicketData:
        """Retrieve ticket data by its identifier."""
        ...


_Input = TypeVar("_Input")
_Result = TypeVar("_Result")


class AgentInterface(ABC, Generic[_Input, _Result]):
    """Common entry point for synchronous and asynchronous agents."""

    @abstractmethod
    def run_agent(self, value: _Input, /) -> _Result: ...


class TicketSummarizerInterface(AgentInterface[TicketData, str]):
    @abstractmethod
    async def run_agent_from_defect_excerpt(self, ticket: DefectExcerpt) -> str: ...


class StreamingEvaluatorInterface(AgentInterface[str, Awaitable[AIEvaluationResult]]):
    @abstractmethod
    async def run_agent(
        self,
        ticket_text: str,
        *,
        ticket_type: str | None = None,
        has_acceptance: bool = False,
        original_fields: str = "",
    ) -> AIEvaluationResult: ...

    @abstractmethod
    def stream_evaluation(
        self,
        ticket_text: str,
        *,
        ticket_type: str | None = None,
        has_acceptance: bool = False,
        original_fields: str = "",
    ) -> AsyncGenerator[str | AIEvaluationResult, None]: ...


class JobHandlerInterface(ABC):
    @abstractmethod
    async def execute(self, job: JobView, policy: KnowledgePolicy, progress) -> dict: ...


class AnalysisPlannerInterface(ABC):
    @abstractmethod
    def prepare(self, ticket, checks, mode): ...


class ScenarioAnalyzerInterface(ABC):
    @abstractmethod
    async def analyze_ticket(self, ticket, ticket_id): ...


class BatchProcessorInterface(ABC):
    @abstractmethod
    def process_next(self) -> None: ...


class JobRepositoryInterface(ABC):
    @abstractmethod
    def worker_lock(self): ...

    @abstractmethod
    def settings(self): ...

    @abstractmethod
    def configure(self, policy: KnowledgePolicy) -> None: ...

    @abstractmethod
    def cancel(self, job_id: int) -> bool: ...

    @abstractmethod
    def enqueue(self, request: SyncRequest) -> JobView: ...

    @abstractmethod
    def history(self) -> list[JobView]: ...

    @abstractmethod
    def claim(self) -> tuple[JobView, KnowledgePolicy] | None: ...

    @abstractmethod
    def record(self, job_id: int, **values) -> None: ...


class GlossaryRepositoryInterface(ABC):
    @abstractmethod
    def entries(self) -> list[Entry]: ...

    @abstractmethod
    def create(self, items: list[dict]) -> list[Entry]: ...

    @abstractmethod
    def update(self, entry: Entry, changes: dict) -> Entry: ...


class GlossarySourceInterface(ABC):
    @abstractmethod
    def scan(self, term: str | None) -> list[Candidate]: ...


class TraceSourceInterface(ABC):
    @abstractmethod
    async def trace_links(self, project: str, ids: list[int]) -> list[dict]: ...


class ScenarioRepositoryInterface(ABC):
    @abstractmethod
    def scenario_data(self, evaluation_id: int) -> tuple[dict | None, dict] | None: ...

    @abstractmethod
    def save_scenarios(self, evaluation_id: int, report: dict) -> dict: ...

    @abstractmethod
    def review_scenario(self, evaluation_id: int, position: int, review: dict) -> bool: ...

    @abstractmethod
    def reviewed_scenarios(self) -> list[tuple[dict, dict]]: ...


class RequirementSourceInterface(ABC):
    @abstractmethod
    async def query_work_item_ids(self, project: str, where_clause: str) -> list[int]: ...

    @abstractmethod
    async def fetch_work_items(
        self, project: str, work_item_ids: list[int], *, fields=None, include_comments=False
    ) -> list[dict]: ...


class RequirementSearchInterface(ABC):
    @abstractmethod
    def search(self, project: str | None, query: str) -> list[RequirementCandidate]: ...


class RequirementCoverageInterface(ABC):
    @abstractmethod
    async def analyze(
        self, ticket: str, candidates: list[RequirementCandidate]
    ) -> RequirementCoverage: ...


class RequirementsRetrieverInterface(ABC):
    """Searches the requirements knowledge base for relevant excerpts."""

    @abstractmethod
    def search(self, query: str, k: int = 5) -> list[Document]:
        """Return the most relevant requirement excerpts for a query."""
        ...


class TestCaseRetrieverInterface(ABC):
    """Searches the indexed test case knowledge base."""

    @abstractmethod
    def search(self, query: str, k: int = 5) -> list[dict]:
        """Return the most relevant test cases for a query."""
        ...


class DefectRetrieverInterface(ABC):
    """Searches the indexed Azure DevOps defects."""

    @abstractmethod
    def search(self, query: str, k: int = 5) -> list[dict]:
        ...


class TestCaseAnalyzerInterface(ABC):
    @abstractmethod
    async def analyze(
        self, ticket_text: str, cases: list[TestCaseExcerpt]
    ) -> TestCaseAnalysis: ...


class DefectAnalyzerInterface(ABC):
    """Analyzes the relationship between a ticket and retrieved defects."""

    @abstractmethod
    async def analyze(self, ticket_text: str, defects: list[dict]) -> str | None:
        ...


class EvaluationRepositoryInterface(ABC):
    """Persists and retrieves ticket evaluations."""

    @abstractmethod
    def save_evaluation(
        self,
        ticket_data: TicketData,
        evaluation: AIEvaluationResult,
        *,
        scenario_report: dict | None = None,
        scenario_reviews: dict | None = None,
        analysis_metadata: dict | None = None,
        duration_seconds: float | None = None,
        requested_checks: list[str] | None = None,
        consulted_requirements: list[RequirementExcerpt] | None = None,
        consulted_test_cases: list[TestCaseExcerpt] | None = None,
        requirement_coverage: RequirementCoverage | None = None,
        test_case_analysis: TestCaseAnalysis | None = None,
        existing_defect_analysis: str | None = None,
        consulted_defects: list[DefectExcerpt] | None = None,
    ) -> EvaluationResponse:
        """Persist a new evaluation and return the saved record."""
        ...

    @abstractmethod
    def get_evaluation(self, evaluation_id: int) -> EvaluationResponse | None: ...

    @abstractmethod
    def save_case_proposals(self, evaluation_id: int, report: dict) -> dict: ...

    @abstractmethod
    def save_requirement_proposals(self, evaluation_id: int, report: dict) -> dict: ...

    @abstractmethod
    def get_evaluations(
        self, limit: int = 20, offset: int = 0
    ) -> tuple[list[EvaluationResponse], int]:
        """Return a paginated list of evaluations and the total count."""
        ...

    @abstractmethod
    def get_evaluations_by_ticket_id(self, ticket_id: str) -> list[EvaluationResponse]:
        """Return all evaluations for a given ticket ID."""
        ...
