"""Analyze each behavior independently, retaining formal and inferred evidence."""

import logging
from collections.abc import Awaitable
from datetime import datetime, timezone
from time import perf_counter

import httpx
from starlette.concurrency import run_in_threadpool

from app.schemas.scenario import Scenario, ScenarioList, ScenarioReport, ScenarioResult, TracePair
from app.schemas.ticket import EvaluationResponse
from app.services.agent.output_language import agent_text
from app.services.analysis_versions import artifact_metadata
from app.services.glossary_service import Vocabulary
from app.services.interfaces import (
    ScenarioAnalyzerInterface, AgentInterface, RequirementCoverageInterface, RequirementSearchInterface,
    TestCaseAnalyzerInterface, TestCaseRetrieverInterface, TraceSourceInterface,
)
from app.services.ticket_service import TicketTriageService

logger = logging.getLogger(__name__)
PROMPT_VERSION = "scenarios-v2"
TEST_LEVELS = {
    "Total": "covered", "Parcial": "partially_covered",
    "Não identificada": "not_covered", "Inconclusiva": "inconclusive",
}


def diagnosis(requirements, tests):
    if "inconclusive" in (requirements, tests):
        return agent_text("scenario_inconclusive")
    if requirements == tests == "covered":
        return agent_text("scenario_covered")
    actions = []
    if requirements != "covered":
        actions.append(agent_text("review_behavior"))
    if tests != "covered":
        actions.append(agent_text("review_tests"))
    return " ".join(actions)


def unique_links(raw: list[dict], ids: set[int]) -> list[dict]:
    """Azure returns both sides of a relation when both endpoints are fetched."""
    unique = {}
    for link in raw:
        source, target = link["source_id"], link["target_id"]
        if source not in ids or target not in ids:
            continue
        relation = link["relation"]
        if relation == "Microsoft.VSTS.Common.TestedBy-Reverse":
            source, target = target, source
            relation = "Microsoft.VSTS.Common.TestedBy-Forward"
        elif relation == "System.LinkTypes.Related":
            source, target = sorted((source, target))
        unique[source, target, relation] = dict(source_id=source, target_id=target, relation=relation)
    return list(unique.values())


def trace_pairs(result: ScenarioResult, links: list[dict] | None) -> list[TracePair]:
    formal = set()
    for link in links or []:
        if link["relation"] == "Microsoft.VSTS.Common.TestedBy-Forward":
            formal.add((link["source_id"], link["target_id"]))
    supported = {r.requirement_id for r in result.requirements.requirements}
    verified = {t.test_case_id for t in result.tests.analysis
                if t.coverage in ("Total", "Parcial") and any(t.covered_scenarios)}
    pairs = []
    for requirement in result.requirements.candidates:
        for case in result.cases:
            key = (requirement.requirement_id, case.case_id)
            inferred = key[0] in supported and key[1] in verified
            if inferred or key in formal:
                pairs.append(TracePair(requirement_id=key[0], case_id=key[1],
                                       formal=None if links is None else key in formal,
                                       inferred=inferred))
    return pairs


class ScenarioService(ScenarioAnalyzerInterface):
    def __init__(
        self, splitter: AgentInterface[str, Awaitable[ScenarioList]],
        requirements: RequirementSearchInterface, cases: TestCaseRetrieverInterface,
        requirement_analyzer: RequirementCoverageInterface, test_analyzer: TestCaseAnalyzerInterface,
        source: TraceSourceInterface, project: str, model: str, embedding_model: str,
        prompt_version: str = PROMPT_VERSION,
        vocabulary: Vocabulary | None = None, use_context: bool = True,
    ):
        self.vocabulary = vocabulary or Vocabulary("", [])
        self.use_context = use_context
        self.splitter = splitter
        self.requirements = requirements
        self.cases = cases
        self.requirement_analyzer = requirement_analyzer
        self.test_analyzer = test_analyzer
        self.source = source
        self.project = project
        self.model = model
        self.embedding_model = embedding_model
        self.prompt_version = (
            f"{prompt_version}-glossary-{self.vocabulary.version}" if self.vocabulary.version else prompt_version
        )

    async def evaluate(self, scenario: Scenario) -> ScenarioResult:
        started = perf_counter()
        query = f"{scenario.behavior}\n{scenario.source}"
        context = self.vocabulary.context(query, self.project) if self.use_context else ""
        query = self.vocabulary.expand(query, self.project)
        candidates = await run_in_threadpool(self.requirements.search, self.project, query)
        raw = await run_in_threadpool(self.cases.search, query, k=3)
        cases = TicketTriageService.serialize_test_cases(raw)
        focus = f"Avalie somente este comportamento: {scenario.behavior}\nTrecho do ticket: {scenario.source}"
        focus += context
        requirements = await self.requirement_analyzer.analyze(focus, candidates)
        tests = await self.test_analyzer.analyze(focus, cases)
        if cases and not tests.analysis:
            ids = ", ".join(str(case.case_id) for case in cases)
            tests = await self.test_analyzer.analyze(
                f"{focus}\nInclua exatamente uma análise para cada ID desta lista: {ids}.", cases
            )
        status = TEST_LEVELS[tests.overall_coverage]
        if not tests.analysis or (
            status == "not_covered" and any(c.coverage != "Não identificada" for c in tests.analysis)
        ):
            status = "inconclusive"
        return ScenarioResult(
            scenario=scenario, requirements=requirements, cases=cases, tests=tests,
            test_status=status, diagnosis=diagnosis(requirements.status, status),
            duration_seconds=round(perf_counter() - started, 3),
        )

    async def analyze(self, evaluation: EvaluationResponse) -> ScenarioReport:
        ticket = evaluation.original_ticket
        if ticket and ticket.project and ticket.project.casefold() != self.project.casefold():
            raise ValueError("Test plan belongs to another project")
        return await self.analyze_ticket(ticket, evaluation.ticket_id,
                                         [evaluation.ticket_title, evaluation.ticket_description])

    async def analyze_ticket(self, ticket, ticket_id, fields=None) -> ScenarioReport:
        fields = fields or []
        if ticket:
            fields = [ticket.title, ticket.description, ticket.acceptance_criteria,
                      ticket.repro_steps, ticket.root_cause_description]
        text = "\n".join(field for field in fields if field and field.strip())
        if not text:
            raise ValueError("Empty ticket")
        split = await self.splitter.run_agent(text)
        results = [await self.evaluate(scenario) for scenario in split.scenarios]
        ids = {int(ticket_id)}
        for result in results:
            ids.update(c.requirement_id for c in result.requirements.candidates)
            ids.update(c.case_id for c in result.cases)
        links = None
        try:
            raw = await self.source.trace_links(self.project, sorted(ids))
            links = unique_links(raw, ids)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            logger.warning("Trace links unavailable: %s", type(exc).__name__)
        for result in results:
            result.pairs = trace_pairs(result, links)
        artifact = artifact_metadata("scenarios", self.prompt_version)
        return ScenarioReport(
            artifact=artifact,
            project=self.project, model=self.model, embedding_model=self.embedding_model,
            prompt_version=f"{self.prompt_version}-{artifact.version}", results=results, links=links,
            analyzed_at=datetime.now(timezone.utc).isoformat(),
        )
