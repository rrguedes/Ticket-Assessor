"""
Abstract interfaces for every major capability.

Dependency Inversion Principle: high-level modules depend on these abstractions,
not on concrete implementations.  Liskov Substitution: every concrete class that
implements an interface must be transparently replaceable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator

from langchain_core.documents import Document

from app.schemas.ticket import (
    AIEvaluationResult,
    DefectExcerpt,
    EvaluationResponse,
    RequirementExcerpt,
    TestCaseExcerpt,
    TicketData,
)


class TicketFetcherInterface(ABC):
    """Fetches a single ticket from an external system."""

    @abstractmethod
    async def fetch_ticket(self, ticket_id: str) -> TicketData:
        """Retrieve ticket data by its identifier."""
        ...


class AIEvaluatorInterface(ABC):
    """Evaluates a ticket using an AI model."""

    @abstractmethod
    async def evaluate_ticket(
        self,
        ticket: TicketData,
        requirements_context: str | None = None,
        test_cases_context: str | None = None,
        existing_defects_context: str | None = None,
    ) -> AIEvaluationResult:
        """Return a structured AI evaluation for the given ticket."""
        ...


class AgentInterface(ABC):
    """Interface padrão para a implementação de agentes"""
    def run_agent(self) -> str: ...


class TicketSummarizerInterface(ABC):
    @abstractmethod
    def run_agent(self, ticket: TicketData) -> str: ...

    @abstractmethod
    async def run_agent_from_defect_excerpt(self, ticket: DefectExcerpt) -> str: ...


class StreamingEvaluatorInterface(AgentInterface):
    @abstractmethod
    async def run_agent(
        self,
        ticket_text: str,
        requirements_context: str | None = None,
        test_cases_context: str | None = None,
        existing_defects_context: str | None = None,
    ) -> AIEvaluationResult: ...

    @abstractmethod
    def stream_evaluation(
        self,
        ticket_text: str,
        requirements_context: str | None = None,
        test_cases_context: str | None = None,
        existing_defects_context: str | None = None,
    ) -> AsyncGenerator[str | AIEvaluationResult, None]: ...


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


class DefectAnalyzerInterface(ABC):
    """Analyzes the relationship between a ticket and retrieved defects."""

    @abstractmethod
    async def analyze(self, ticket_text: str, defects: list[dict]) -> str:
        ...


class EvaluationRepositoryInterface(ABC):
    """Persists and retrieves ticket evaluations."""

    @abstractmethod
    def save_evaluation(
        self,
        ticket_data: TicketData,
        evaluation: AIEvaluationResult,
        *,
        consulted_requirements: list[RequirementExcerpt] | None = None,
        consulted_test_cases: list[TestCaseExcerpt] | None = None,
        existing_defect_analysis: str | None = None,
        consulted_defects: list[DefectExcerpt] | None = None,
    ) -> EvaluationResponse:
        """Persist a new evaluation and return the saved record."""
        ...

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


class Agent(ABC):
    """Interface padrão para a implementação de agentes"""

    @abstractmethod
    def run_agent() -> str: ...
