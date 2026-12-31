from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes import tickets
from app.database.connection import Base
from app.database.models import TicketEvaluation
from app.i18n import language
from app.schemas.requirement_coverage import RequirementCoverage
from app.schemas.scenario import ScenarioList, ScenarioReferences, ScenarioReview
from app.schemas.ticket import TestCaseAnalysis as CaseAnalysis
from app.services.agent.rag.hybrid import HybridRanker
from app.services.agent.context_budget import ContextBudgetError
from app.services.agent.scenario_splitter import PROMPT, ScenarioSplitter
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.scenario_benchmark import benchmark, metrics
from app.services.scenario_service import ScenarioService, trace_pairs


def test_lexical_rescue_and_cache_refresh():
    ranker = HybridRanker({"CAD": "dispatch"})
    assert ranker.expand("cad") == "cad\ndispatch"
    store = MagicMock()
    store.get.return_value = dict(
        metadatas=[{"case_id": 1}, {"case_id": 2}], documents=["normal", "ERR-42"]
    )
    for name in ("one", "one", "two"):
        matches = ranker.rank(name, store, 2, "ERR-42", [({"case_id": 1}, "normal", .1)], "case_id", 2)
        assert [m[0]["case_id"] for m in matches] == [2, 1]
    assert store.get.call_count == 2


@pytest.mark.asyncio
async def test_splitter_budgets_numbered_sources_and_glossary(monkeypatch):
    factory = MagicMock()
    model = factory.return_value
    model.num_ctx = 8192 + len(PROMPT) + 1000
    monkeypatch.setattr("app.services.agent.scenario_splitter.chat_model", factory)
    monkeypatch.setattr("app.services.agent.context_budget.text_counter", lambda _: len)
    vocabulary = MagicMock()
    glossary = "\n\n" + "G" * 200
    vocabulary.context.return_value = glossary
    logs = "".join(f"12:00:01.{i} SYS event {i}\n" for i in range(100))
    original = "Ticket\n" + logs + "Block command."
    calls = []

    def respond(prompt):
        message = prompt.messages[-1].content
        calls.append(message)
        assert message.endswith(glossary) and len(message) <= 1000
        lines = message.removesuffix(glossary).splitlines()
        assert any("omitido" in line for line in lines)
        assert all("] [" not in line for line in lines)
        number = int(lines[-1].split("]")[0][1:])
        return ScenarioReferences(scenarios=[dict(behavior="Block command", source_number=number)])

    model.with_structured_output.return_value = RunnableLambda(respond)
    splitter = ScenarioSplitter(vocabulary)
    result = await splitter.run_agent(original)
    assert result.scenarios[0].source == "Block command."
    with pytest.raises(ContextBudgetError):
        await splitter.run_agent("A" * 810)
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_splitter_grounds_sources(monkeypatch):
    model = MagicMock()
    references = ScenarioReferences(scenarios=[
        dict(behavior="Block command", source_number=2),
        dict(behavior="Block command", source_number=2),
        dict(behavior="Raise alarm", source_number=3),
    ])
    model.return_value.with_structured_output.return_value = RunnableLambda(lambda _: references)
    monkeypatch.setattr("app.services.agent.scenario_splitter.chat_model", model)
    split = await ScenarioSplitter().run_agent("Failure\nBlock. Alarm.")
    assert [s.source for s in split.scenarios] == ["Block.", "Alarm."]
    with pytest.raises(ValueError):
        await ScenarioSplitter().run_agent("No evidence")


@pytest.fixture
def service():
    splitter = AsyncMock()
    splitter.run_agent.return_value = ScenarioList(scenarios=[
        dict(behavior=b, source=b) for b in ["Block command", "Raise alarm"]
    ])
    candidate = dict(requirement_id=10, title="Block", requirement_type="Requirement",
                     state="New", revision=1, project="RUMO", hierarchy="Product",
                     url="https://example.org/10", content="Block command")
    req = AsyncMock()
    req.analyze.return_value = RequirementCoverage(
        status="covered", summary="Specified", candidates=[candidate], gaps=[],
        requirements=[dict(requirement_id=10, justification="Matches", evidence="Block command")],
    )
    tests = AsyncMock()
    tests.analyze.return_value = CaseAnalysis(
        analysis=[dict(test_case_id=20, coverage="Total", similarity="Alta", justification="Covers",
                       covered_scenarios=["Block"], coverage_gaps=[])],
        overall_coverage="Total", conclusion="Covered",
    )
    source = AsyncMock()
    source.trace_links.return_value = [
        dict(source_id=20, target_id=10, relation="Microsoft.VSTS.Common.TestedBy-Reverse"),
        dict(source_id=10, target_id=20, relation="Microsoft.VSTS.Common.TestedBy-Forward"),
        dict(source_id=10, target_id=999, relation="System.LinkTypes.Related"),
    ]
    search = MagicMock()
    search.search.return_value = [dict(case_id=20, title="Block", content="Test")]
    return ScenarioService(splitter, MagicMock(), search, req, tests, source, "RUMO", "ai", "embed")


@pytest.mark.asyncio
async def test_scenario_language_versions(service, saved_evaluation):
    original = await service.analyze(saved_evaluation)
    token = language.set("en-US")
    try:
        report = await service.analyze(saved_evaluation)
    finally:
        language.reset(token)
    assert report.artifact.language == "en-US"
    assert report.artifact.version != original.artifact.version
    assert report.prompt_version != original.prompt_version
    assert report.results[0].diagnosis.startswith("The scenario is specified")
    assert type(report).model_validate(report.model_dump(exclude={"artifact"})).artifact is None


@pytest.mark.asyncio
async def test_independent_queries_and_trace_evidence(service, saved_evaluation):
    report = await service.analyze(saved_evaluation)
    assert len(report.results) == 2
    assert len(report.links) == 1
    assert service.cases.search.call_count == 2
    assert service.requirements.search.call_count == 2
    assert len({c.args[1] for c in service.requirements.search.call_args_list}) == 2
    result = report.results[0]
    assert result.pairs[0].formal and result.pairs[0].inferred
    assert trace_pairs(result, [dict(source_id=10, target_id=20,
                                     relation="System.LinkTypes.Related")])[0].formal is False
    service.source.trace_links.side_effect = httpx.ConnectError("offline")
    report = await service.analyze(saved_evaluation)
    assert report.links is None
    assert report.results[0].pairs[0].formal is None
    review = ScenarioReview(requirements="partially_covered", tests="inconclusive",
                            requirement_ids=[10, 99])
    summary = metrics([(result, review)])
    assert summary["requirements"]["recall"] == .5
    assert summary["requirements"]["false_coverage"] == 1
    assert summary["tests"]["accuracy"] is None
    assert benchmark([(report.model_dump(), {"0": review.model_dump()})], "other") == []


@pytest.mark.asyncio
async def test_azure_reads_links_only():
    client = AzureDevOpsTicketFetcher("https://example.org", "RUMO", "fake")
    client.fetch_work_items = AsyncMock(return_value=[dict(
        id=10, fields={"System.TeamProject": "RUMO"},
        relations=[dict(rel="Microsoft.VSTS.Common.TestedBy-Forward",
                        url="https://example.org/_apis/wit/workItems/20"),
                   dict(rel="AttachedFile", url="https://example.org/attachments/1")],
    )])
    links = await client.trace_links("RUMO", [10])
    assert len(links) == 1 and links[0]["target_id"] == 20
    with pytest.raises(ValueError):
        await client.trace_links("Other", [10])


def test_saved_review_and_benchmark(service, monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(TicketEvaluation(id=1, ticket_id="42", ticket_title="Block command. Raise alarm.",
                                score=7, feedback="ok", verdict="ok"))
        db.commit()
        app = FastAPI()
        app.include_router(tickets.router)
        app.dependency_overrides[tickets.get_db] = lambda: db
        app.dependency_overrides[tickets._get_scenario_service] = lambda: service
        monkeypatch.setattr(tickets, "get_settings", lambda: MagicMock(azure_devops_project="RUMO"))
        path = "/tickets/evaluations/1/scenarios"
        with TestClient(app) as client:
            assert client.get(path).json() == {"report": None, "reviews": {}}
            assert client.post(path).status_code == 200
            assert client.post(path).status_code == 200
            service.splitter.run_agent.assert_awaited_once()
            review = dict(requirements="covered", tests="not_covered", requirement_ids=[10])
            assert client.put(path + "/9/review", json=review).status_code == 404
            assert client.put(path + "/0/review", json=review).status_code == 200
            assert client.get(path).json()["reviews"]["0"]["requirements"] == "covered"
            summary = client.get("/tickets/scenario-benchmark").json()[0]
            assert summary["samples"] == 1 and summary["requirements"]["recall"] == 1
            assert summary["tests"]["false_coverage"] == 1
            assert client.put(path + "/0/review", json={**review, "case_ids": [1]}).status_code == 422
            assert client.get("/tickets/evaluations/99/scenarios").status_code == 404


def test_review_rejects_duplicate_ids():
    with pytest.raises(ValidationError):
        ScenarioReview(requirements="covered", tests="covered", case_ids=[1, 1])
