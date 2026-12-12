"""
Ticket Triage Service — the application's core orchestrator.

Dependency Inversion Principle: depends on the three abstract interfaces, never
on concrete classes.  Business logic lives here; infrastructure concerns are
pushed to the concrete implementations injected at construction time.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import aclosing

from langchain_core.documents import Document
from starlette.concurrency import run_in_threadpool

from app.schemas.ticket import (
    EvaluationResponse,
    RequirementExcerpt,
    TestCaseExcerpt,
    TicketData,
)
from app.services.interfaces import (
    AgentInterface,
    EvaluationRepositoryInterface,
    RequirementsRetrieverInterface,
    StreamingEvaluatorInterface,
    TestCaseRetrieverInterface,
    TicketFetcherInterface,
)
from app.services.agent.ticket_summarizer_agent import TicketSummarizerAgent


class TicketTriageService:
    """
    Orchestrates the end-to-end ticket triage workflow:

      1. Fetch ticket details from the external tracker.
      2. Ask the AI evaluator to score and comment on it.
      3. Persist the evaluation for future retrieval.
    """

    def __init__(
        self,
        ticket_fetcher: TicketFetcherInterface,
        ai_evaluator: StreamingEvaluatorInterface,
        summarizer: AgentInterface,
        evaluation_repo: EvaluationRepositoryInterface,
        requirements_retriever: RequirementsRetrieverInterface | None = None,
        test_case_retriever: TestCaseRetrieverInterface | None = None,
    ) -> None:
        self._ticket_fetcher = ticket_fetcher
        self._ai_evaluator = ai_evaluator
        self._evaluation_repo = evaluation_repo
        self._requirements_retriever = requirements_retriever
        self._test_case_retriever = test_case_retriever
        self._summarizer = summarizer

    async def evaluate_ticket(
        self,
        ticket_id: str,
        check_documents: bool = False,
        check_test_cases: bool = False,
    ) -> EvaluationResponse:
        async with aclosing(
            self._evaluate(ticket_id, check_documents, check_test_cases, stream=False)
        ) as events:
            async for _, payload in events:
                if isinstance(payload, EvaluationResponse):
                    return payload
        raise RuntimeError("Evaluation ended without a saved result.")

    def stream_evaluation(
        self,
        ticket_id: str,
        check_documents: bool = False,
        check_test_cases: bool = False,
    ) -> AsyncGenerator[tuple[str, str | EvaluationResponse], None]:
        return self._evaluate(ticket_id, check_documents, check_test_cases, stream=True)

    async def _evaluate(
        self,
        ticket_id: str,
        check_documents: bool,
        check_test_cases: bool,
        *,
        stream: bool,
    ) -> AsyncGenerator[tuple[str, str | EvaluationResponse], None]:
        yield "status", "Buscando ticket no Azure DevOps…"
        ticket_data = await self._ticket_fetcher.fetch_ticket(ticket_id)

        ticket_text = self._summarizer.run_agent(ticket_data)
        requirements_context = None
        requirement_documents: list[Document] = []
        test_cases: list[dict] = []
        test_cases_context = None
        if check_documents and self._requirements_retriever is not None:
            yield "status", "Consultando requisitos…"
            requirement_documents = await run_in_threadpool(
                self._requirements_retriever.search,
                self._build_requirements_query(ticket_data), k=3
            )
            requirements_context = self._format_requirements_context(
                requirement_documents
            )

        if check_test_cases:
            if self._test_case_retriever is None:
                raise RuntimeError(
                    "O serviço de busca dos casos de teste não está configurado."
                )
            yield "status", "Consultando casos de teste…"
            test_cases = await run_in_threadpool(
                self._test_case_retriever.search,
                self._build_test_cases_query(ticket_data), k=3
            )
            test_cases_context = self._format_test_cases_context(test_cases)

        evaluation_context = {}
        if requirements_context:
            evaluation_context["requirements_context"] = requirements_context
        if test_cases_context is not None:
            evaluation_context["test_cases_context"] = test_cases_context
        yield "status", "Gerando avaliação…"
        if stream:
            ai_result = None
            async with aclosing(
                self._ai_evaluator.stream_evaluation(ticket_text, **evaluation_context)
            ) as events:
                async for event in events:
                    if isinstance(event, str):
                        yield "preview", event
                    else:
                        ai_result = event
            if ai_result is None:
                raise RuntimeError("Evaluation stream ended without a result.")
        else:
            ai_result = await self._ai_evaluator.run_agent(ticket_text, **evaluation_context)
        yield "status", "Salvando avaliação…"
        saved_evaluation = await run_in_threadpool(
            self._evaluation_repo.save_evaluation, ticket_data, ai_result
        )
        response_updates = {}
        if requirement_documents:
            response_updates["consulted_requirements"] = self._serialize_requirements(
                requirement_documents
            )
        if check_test_cases:
            response_updates["test_case_coverage"] = ai_result.test_case_coverage or (
                "Nenhum caso relevante foi encontrado no RAG; não há evidência "
                "suficiente para confirmar cobertura."
                if not test_cases
                else "A IA não forneceu uma conclusão de cobertura para os casos recuperados."
            )
            response_updates["consulted_test_cases"] = self._serialize_test_cases(
                test_cases
            )
        yield "result", (
            saved_evaluation.model_copy(update=response_updates)
            if response_updates
            else saved_evaluation
        )

    @staticmethod
    def _build_requirements_query(ticket_data: TicketData) -> str:
        """Build a semantic query from the ticket's searchable fields."""
        fields = [
            ticket_data.title,
            ticket_data.description,
            ticket_data.acceptance_criteria,
            ticket_data.ticket_type,
            ticket_data.tags,
        ]
        return "\n".join(value for value in fields if value)

    @staticmethod
    def _build_test_cases_query(ticket_data: TicketData) -> str:
        """Include reproduction evidence when searching for test coverage."""
        fields = [
            ticket_data.title,
            ticket_data.description,
            ticket_data.acceptance_criteria,
            ticket_data.repro_steps,
            ticket_data.fix_description,
            ticket_data.ticket_type,
            ticket_data.tags,
            *ticket_data.comments,
        ]
        return "\n".join(value for value in fields if value)

    @staticmethod
    def _format_requirements_context(documents: list[Document]) -> str | None:
        if not documents:
            return None

        excerpts = []
        for index, document in enumerate(documents, start=1):
            collection = document.metadata.get("collection", "unknown")
            page = document.metadata.get("page", "unknown")
            excerpts.append(
                f"[Trecho {index} | collection={collection} | página={page}]\n"
                f"{document.page_content}"
            )
        return "\n\n".join(excerpts)

    @staticmethod
    def _format_test_cases_context(test_cases: list[dict]) -> str:
        if not test_cases:
            return (
                "A busca no índice não encontrou casos de teste relevantes. "
                "Não há evidência suficiente para afirmar cobertura ou ausência de cobertura."
            )

        excerpts = []
        for case in test_cases:
            excerpts.append(
                f"[Caso #{case['case_id']} | título={case.get('title', '')} | "
                f"produtos={case.get('products', '')}]\n{case['content']}"
            )
        return "\n\n".join(excerpts)

    @staticmethod
    def _serialize_requirements(
        documents: list[Document],
    ) -> list[RequirementExcerpt]:
        return [
            RequirementExcerpt(
                content=document.page_content,
                collection=str(document.metadata.get("collection", "unknown")),
                page=(
                    document.metadata.get("page")
                    if isinstance(document.metadata.get("page"), int)
                    else None
                ),
                similarity_score=(
                    float(document.metadata["similarity_score"])
                    if document.metadata.get("similarity_score") is not None
                    else None
                ),
            )
            for document in documents
        ]

    @staticmethod
    def _serialize_test_cases(test_cases: list[dict]) -> list[TestCaseExcerpt]:
        excerpts = []
        for case in test_cases:
            title = str(case.get("title", ""))
            if not title:
                title = (
                    str(case.get("content", ""))
                    .splitlines()[0]
                    .removeprefix("Título: ")
                )
            raw_products = case.get("products", "")
            products = (
                [product for product in raw_products.split(",") if product]
                if isinstance(raw_products, str)
                else list(raw_products)
            )
            excerpts.append(
                TestCaseExcerpt(
                    case_id=int(case["case_id"]),
                    title=title,
                    products=products,
                    url=str(case.get("url", "")),
                    content=str(case.get("content", "")),
                    distance=(
                        float(case["distance"])
                        if case.get("distance") is not None
                        else None
                    ),
                )
            )
        return excerpts

    def get_all_evaluations(
        self, limit: int = 20, offset: int = 0
    ) -> tuple[list[EvaluationResponse], int]:
        """Return a paginated list of all evaluations and the total count."""
        return self._evaluation_repo.get_evaluations(limit, offset)

    def get_evaluations_by_ticket(self, ticket_id: str) -> list[EvaluationResponse]:
        """Return every evaluation ever created for the given ticket."""
        return self._evaluation_repo.get_evaluations_by_ticket_id(ticket_id)
