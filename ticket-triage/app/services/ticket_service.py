"""
Ticket Triage Service — the application's core orchestrator.

Dependency Inversion Principle: depends on the three abstract interfaces, never
on concrete classes.  Business logic lives here; infrastructure concerns are
pushed to the concrete implementations injected at construction time.
"""
from __future__ import annotations

import asyncio
import logging
from time import perf_counter
from collections.abc import AsyncGenerator
from contextlib import aclosing

from langchain_core.documents import Document
from starlette.concurrency import run_in_threadpool

from app.schemas.requirement_coverage import RequirementCoverage
from app.schemas.ticket import (
    AIEvaluationResult,
    DefectAnalysis,
    DefectExcerpt,
    EvaluationResponse,
    RequirementExcerpt,
    TestCaseExcerpt,
    TicketData,
)
from app.services.agent.output_language import agent_text
from app.services.glossary_service import Vocabulary
from app.services.interfaces import (
    AnalysisPlannerInterface,
    ScenarioAnalyzerInterface,
    TicketSummarizerInterface,
    DefectAnalyzerInterface,
    DefectRetrieverInterface,
    EvaluationRepositoryInterface,
    RequirementCoverageInterface,
    RequirementSearchInterface,
    RequirementsRetrieverInterface,
    StreamingEvaluatorInterface,
    TestCaseAnalyzerInterface,
    TestCaseRetrieverInterface,
    TicketFetcherInterface,
)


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
        summarizer: TicketSummarizerInterface,
        evaluation_repo: EvaluationRepositoryInterface,
        requirements_retriever: RequirementsRetrieverInterface | None = None,
        test_case_retriever: TestCaseRetrieverInterface | None = None,
        defect_retriever: DefectRetrieverInterface | None = None,
        defect_analyzer: DefectAnalyzerInterface | None = None,
        test_case_analyzer: TestCaseAnalyzerInterface | None = None,
        requirement_search: RequirementSearchInterface | None = None,
        requirement_analyzer: RequirementCoverageInterface | None = None,
        vocabulary: Vocabulary | None = None,
        planner: AnalysisPlannerInterface | None = None,
        scenarios: ScenarioAnalyzerInterface | None = None,
    ) -> None:
        self._planner = planner
        self._scenarios = scenarios
        self.reused_evaluation = False
        self._vocabulary = vocabulary or Vocabulary("", [])
        self._requirement_search = requirement_search
        self._requirement_analyzer = requirement_analyzer
        self._ticket_fetcher = ticket_fetcher
        self._ai_evaluator = ai_evaluator
        self._evaluation_repo = evaluation_repo
        self._requirements_retriever = requirements_retriever
        self._test_case_retriever = test_case_retriever
        self._test_case_analyzer = test_case_analyzer
        self._defect_retriever = defect_retriever
        self._defect_analyzer = defect_analyzer
        self._summarizer = summarizer

    async def evaluate_ticket(
        self,
        ticket_id: str,
        check_documents: bool = False,
        check_test_cases: bool = False,
        check_existing_defects: bool = False,
        check_requirements: bool = False,
        mode: str = "full",
        check_scenarios: bool = False,
    ) -> EvaluationResponse:
        async with aclosing(
            self._evaluate(
                ticket_id,
                check_documents,
                check_test_cases,
                check_existing_defects,
                check_requirements=check_requirements,
                stream=False, mode=mode, check_scenarios=check_scenarios,
            )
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
        check_existing_defects: bool = False,
        check_requirements: bool = False,
        mode: str = "full",
        check_scenarios: bool = False,
    ) -> AsyncGenerator[tuple[str, str | EvaluationResponse], None]:
        return self._evaluate(
            ticket_id,
            check_documents,
            check_test_cases,
            check_existing_defects,
            check_requirements=check_requirements,
            stream=True, mode=mode, check_scenarios=check_scenarios,
        )

    async def _evaluate(
        self,
        ticket_id: str,
        check_documents: bool,
        check_test_cases: bool,
        check_existing_defects: bool,
        *,
        check_requirements: bool,
        stream: bool,
        mode: str,
        check_scenarios: bool = False,
    ) -> AsyncGenerator[tuple[str, str | EvaluationResponse], None]:
        started = perf_counter()
        yield "status", "Buscando ticket…"
        ticket_data = await self._ticket_fetcher.fetch_ticket(ticket_id)
        checks = [name for name, enabled in (
            ("scenarios", check_scenarios),
            ("requirements", check_requirements), ("documents", check_documents),
            ("test_cases", check_test_cases), ("existing_defects", check_existing_defects)
        ) if enabled]
        metadata, previous = None, None
        self.reused_evaluation = False
        if self._planner:
            metadata, previous = await run_in_threadpool(
                self._planner.prepare, ticket_data, ["quality", *checks], mode
            )
        reuse = metadata["reused"] if metadata else []
        if previous and not metadata["reasons"]:
            self.reused_evaluation = True
            yield "status", "Avaliação atualizada. Reutilizando resultado."
            # A prior run can include extra checks that have not been verified now.
            visible = {key: value for key, value in previous.artifacts.items() if key == "quality" or key in checks}
            hidden = {"artifacts": visible}
            if previous.analysis_metadata:
                hidden["analysis_metadata"] = {
                    **previous.analysis_metadata, "artifacts": {k: v.model_dump() for k, v in visible.items()}
                }
            if "requirements" not in checks:
                hidden["requirement_coverage"] = None
            if "test_cases" not in checks:
                hidden.update(consulted_test_cases=[], test_case_analysis=None, test_case_coverage=None)
            if "documents" not in checks:
                hidden["consulted_requirements"] = []
            if "existing_defects" not in checks:
                hidden.update(consulted_defects=[], existing_defect_analysis=None)
            yield "result", previous.model_copy(update={**hidden, "requested_checks": checks})
            return
        if reuse:
            yield "status", f"Reutilizando {len(reuse)} análises válidas."
        needs_summary = any(key not in reuse for key in ["quality", *checks]
                            if key not in ("documents", "requirements", "scenarios"))
        ticket_text = ""
        if needs_summary:
            yield "status", "Resumindo ticket..."
            ticket_text = await run_in_threadpool(self._summarizer.run_agent, ticket_data)
        defect_query = self._vocabulary.expand(ticket_text, ticket_data.project)
        ticket_text += self._vocabulary.context(
            self._build_test_cases_query(ticket_data), ticket_data.project
        )
        requirement_documents: list[Document] = []
        test_cases: list[TestCaseExcerpt] = []
        defects = []
        defect_excerpts: list[DefectExcerpt] = []
        defect_analysis = None
        if check_documents and "documents" not in reuse and self._requirements_retriever is not None:
            yield "status", "Consultando requisitos…"
            requirement_documents = await run_in_threadpool(
                self._requirements_retriever.search,
                self._vocabulary.expand(self._build_requirements_query(ticket_data), ticket_data.project),
                k=3,
            )

        if "test_cases" in reuse:
            test_cases = previous.consulted_test_cases
        elif check_test_cases:
            if self._test_case_retriever is None or self._test_case_analyzer is None:
                raise RuntimeError(
                    "O serviço de busca dos casos de teste não está configurado."
                )
            yield "status", "Consultando casos de teste…"
            raw_cases = await run_in_threadpool(
                self._test_case_retriever.search,
                self._vocabulary.expand(self._build_test_cases_query(ticket_data), ticket_data.project), k=3
            )
            test_cases = self.serialize_test_cases(raw_cases)

        if "existing_defects" in reuse:
            defect_excerpts = previous.consulted_defects
        elif check_existing_defects:
            if self._defect_retriever is None or self._defect_analyzer is None:
                raise RuntimeError(
                    "O serviço de busca e análise de defeitos não está configurado."
                )
            yield "status", "Consultando defeitos existentes…"
            # Reserve one extra match in case the current work item is indexed.
            limit = 3
            raw_defects = await run_in_threadpool(
                self._defect_retriever.search, defect_query, k=limit + 1
            )
            candidates = [
                defect for defect in raw_defects
                if str(defect["defect_id"]) != ticket_data.ticket_id
            ]
            defect_excerpts = self._serialize_defects(candidates[:limit])
            if defect_excerpts:
                yield "status", "Preparando resumos dos defeitos..."
            summaries = await asyncio.gather(*(
                self._summarizer.run_agent_from_defect_excerpt(defect)
                for defect in defect_excerpts
            ))
            defects = [
                {**defect.model_dump(exclude={"content"}), "summary": summary}
                for defect, summary in zip(defect_excerpts, summaries, strict=True)
            ]
        if check_test_cases and check_existing_defects and not {"test_cases", "existing_defects"}.intersection(reuse):
            yield "status", "Comparando defeitos e analisando cobertura dos testes..."
        elif check_test_cases and "test_cases" not in reuse:
            yield "status", "Analisando cobertura dos testes..."
        elif check_existing_defects and "existing_defects" not in reuse:
            yield "status", "Comparando defeitos..."

        original_fields = (
            ("Título", ticket_data.title),
            ("Critérios de aceite", ticket_data.acceptance_criteria),
            ("Passos de reprodução", ticket_data.repro_steps),
            ("Causa raiz", ticket_data.root_cause_description),
        )
        evaluation_context = {
            "original_fields": "\n\n".join(
                f"{label}:\n{value}" for label, value in original_fields if value and value.strip()
            ),
            "ticket_type": ticket_data.ticket_type,
            "has_acceptance": bool((ticket_data.acceptance_criteria or "").strip()),
        }
        yield "status", "Gerando avaliação…"
        tasks = []
        case_task = defect_task = requirement_task = None
        try:
            if check_requirements and "requirements" not in reuse:
                yield "status", "Consultando e analisando cobertura de requisitos…"
                requirement_task = asyncio.create_task(self._analyze_requirements(ticket_data))
                tasks.append(requirement_task)
            if check_test_cases and "test_cases" not in reuse and self._test_case_analyzer is not None:
                case_task = asyncio.create_task(
                    self._test_case_analyzer.analyze(ticket_text, test_cases)
                )
                tasks.append(case_task)
            if check_existing_defects and "existing_defects" not in reuse and self._defect_analyzer is not None:
                defect_task = asyncio.create_task(
                    self._defect_analyzer.analyze(ticket_text, defects)
                )
                tasks.append(defect_task)
            if "quality" in reuse:
                ai_result = AIEvaluationResult.model_validate(previous.model_dump(
                    include=set(AIEvaluationResult.model_fields)
                ))
            elif stream:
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
            report = await requirement_task if requirement_task else None
            case_analysis = await case_task if case_task else None
            defect_analysis = await defect_task if defect_task else None
            if "existing_defects" in reuse:
                defect_analysis = previous.existing_defect_analysis
            if "test_cases" in reuse:
                case_analysis = previous.test_case_analysis
            if "requirements" in reuse:
                report = previous.requirement_coverage
        finally:
            for task in tasks:
                task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
        invalid_defects = check_existing_defects and defect_analysis is None
        if invalid_defects:
            defect_analysis = DefectAnalysis(
                analysis=[],
                conclusion=agent_text("invalid_defects"),
            ).model_dump_json()
        coverage = case_analysis.conclusion if case_analysis else None
        yield "status", "Salvando avaliação…"
        save_options = {
            "duration_seconds": perf_counter() - started,
            "requested_checks": checks,
            "consulted_requirements": (previous.consulted_requirements if "documents" in reuse
                                       else self._serialize_requirements(requirement_documents)),
            "consulted_test_cases": test_cases,
            "test_case_analysis": case_analysis,
        }
        if check_scenarios:
            if "scenarios" in reuse:
                saved_scenarios = await run_in_threadpool(self._evaluation_repo.scenario_data, previous.id)
                save_options["scenario_report"], save_options["scenario_reviews"] = saved_scenarios
            else:
                try:
                    scenarios = await self._scenarios.analyze_ticket(ticket_data, ticket_id)
                    save_options["scenario_report"] = scenarios.model_dump(mode="json")
                    if scenarios.links is None or any(
                        r.requirements.retryable or (r.cases and not r.tests.analysis)
                        for r in scenarios.results
                    ):
                        metadata["retryable"].append("scenarios")
                except Exception:
                    logging.getLogger(__name__).exception("Scenario analysis unavailable")
                    metadata["retryable"].append("scenarios")
            save_options["duration_seconds"] = perf_counter() - started
        if metadata:
            retryable = metadata["retryable"]
            if check_requirements and (not report or report.retryable):
                retryable.append("requirements")
            if check_test_cases and (not case_analysis or (test_cases and not case_analysis.analysis)):
                retryable.append("test_cases")
            if check_documents and not save_options["consulted_requirements"]:
                retryable.append("documents")
            if getattr(self._summarizer, "degraded", False) is True:
                retryable.extend(k for k in ["quality", *checks]
                                 if k not in reuse and k in ("quality", "existing_defects", "test_cases"))
            if invalid_defects or (check_existing_defects and getattr(self._summarizer, "defect_degraded", False) is True):
                retryable.append("existing_defects")
            metadata["retryable"] = sorted(set(retryable))
            save_options["analysis_metadata"] = metadata
        if report:
            save_options["requirement_coverage"] = report
        if check_existing_defects:
            save_options["existing_defect_analysis"] = defect_analysis
            save_options["consulted_defects"] = defect_excerpts
        saved_evaluation = await run_in_threadpool(
            self._evaluation_repo.save_evaluation,
            ticket_data,
            ai_result.model_copy(update={"test_case_coverage": coverage}),
            **save_options,
        )
        yield "result", saved_evaluation

    async def _analyze_requirements(self, ticket: TicketData) -> RequirementCoverage:
        candidates = []
        try:
            if not self._requirement_search or not self._requirement_analyzer:
                return RequirementCoverage.inconclusive(agent_text("requirements_unconfigured"))
            query = self._build_test_cases_query(ticket)
            if ticket.root_cause_description:
                query += "\n" + ticket.root_cause_description
            candidates = await run_in_threadpool(
                self._requirement_search.search, ticket.project, self._vocabulary.expand(query, ticket.project)
            )
            scenario = ticket.model_dump_json(include={
                "title", "description", "acceptance_criteria", "repro_steps",
                "fix_description", "root_cause_description", "comments",
            }, exclude_none=True)
            scenario += self._vocabulary.context(query, ticket.project)
            return await self._requirement_analyzer.analyze(scenario, candidates)
        except Exception:
            logging.getLogger(__name__).exception("Requirement coverage unavailable")
            return RequirementCoverage.inconclusive(
                agent_text("requirements_unavailable"), candidates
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
    def serialize_test_cases(test_cases: list[dict]) -> list[TestCaseExcerpt]:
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

    @staticmethod
    def _serialize_defects(defects: list[dict[str, str]]) -> list[DefectExcerpt]:
        return [
            DefectExcerpt(
                defect_id=int(defect["defect_id"]),
                project=str(defect["project"]),
                title=str(defect.get("title", "")),
                ticket_type=str(defect.get("ticket_type") or "") or None,
                state=str(defect.get("state") or "") or None,
                priority=str(defect.get("priority") or "") or None,
                created_at=str(defect.get("created_at") or "") or None,
                url=str(defect["url"]),
                content=str(defect["content"]),
                distance=(
                    float(defect["distance"])
                    if defect.get("distance") is not None
                    else None
                ),
            )
            for defect in defects
        ]

    def get_all_evaluations(
        self, limit: int = 20, offset: int = 0
    ) -> tuple[list[EvaluationResponse], int]:
        """Return a paginated list of all evaluations and the total count."""
        return self._evaluation_repo.get_evaluations(limit, offset)

    def get_evaluations_by_ticket(self, ticket_id: str) -> list[EvaluationResponse]:
        """Return every evaluation ever created for the given ticket."""
        return self._evaluation_repo.get_evaluations_by_ticket_id(ticket_id)
