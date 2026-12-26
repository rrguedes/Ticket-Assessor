import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import chromadb
import pytest
from ollama import ResponseError
from langchain_core.runnables import RunnableLambda
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.connection import Base
from app.services.evaluation_repository import PostgreSQLEvaluationRepository

from app.schemas.requirement_coverage import (
    CoverageDecision, RequirementCandidate, RequirementCoverage, RequirementSource,
)
from app.services.agent.rag.requirement_index import RequirementIndex
from app.services.agent.requirement_coverage_analyzer import RequirementCoverageAnalyzer
from app.services.requirement_index_sync import RequirementIndexSync
from app.services.requirement_service import build_context
from app.services.ticket_service import TicketTriageService


def node(kind, title, parent=None):
    return {
        "System.TeamProject": "Example", "System.WorkItemType": kind,
        "System.Title": title, "System.Parent": parent, "System.State": "Active",
        "System.Description": "<p>Stop the train</p>", "System.Rev": 1,
        "System.ChangedDate": "2026-01-01",
    }


@pytest.fixture
def tree():
    nodes = {
        1: node("Product", "First"),
        2: node("Epic", "Safety", 1),
        3: node("Suite", "Operations", 2),
        4: node("Suite", "Start", 3),
        5: node("Requirement", "Block", 4),
        6: node("Security", "Notify", 2),
        7: node("Product", "Other"),
        8: node("Requirement", "Other rule", 7),
    }
    source = RequirementSource(
        key="example", project="Example", root_type="Product", root_work_item_ids=[1],
        requirement_types=["Requirement", "Security"], content_fields=["System.Description"],
        excluded_states=["Removed"],
    )
    client = AsyncMock()
    client.query_work_item_ids.return_value = [5, 6, 8]
    client.fetch_work_items.side_effect = lambda project, ids, **kw: [
        {"id": i, "fields": nodes[i]} for i in ids
    ]
    return RequirementIndexSync(client, source), nodes


@pytest.mark.asyncio
async def test_incremental_reconciles_ancestors_without_reloading_bodies(tree):
    sync, nodes = tree
    first = await sync.sync()
    assert set(first) == {"5", "6"}
    assert sync.skipped == {"excluded_state": 0, "outside_roots": 1}
    assert first["5"]["content"] == "Stop the train"
    nodes[3]["System.Title"] = "Renamed"
    nodes[6]["System.State"] = "Removed"
    sync.client.fetch_work_items.reset_mock()
    second = await sync.sync(first)
    assert set(second) == {"5"}
    assert second["5"]["hierarchy"] == "First > Safety > Renamed > Start"
    assert all(call.kwargs["fields"] for call in sync.client.fetch_work_items.await_args_list)
    nodes[5]["System.Rev"] = 2
    nodes[5]["System.Description"] = "New"
    assert (await sync.sync(second))["5"]["content"] == "New"
    nodes[4]["System.Parent"] = 7
    assert not await sync.sync(second)


@pytest.mark.asyncio
async def test_incomplete_or_invalid_hierarchy_fails_closed(tree):
    sync, nodes = tree
    nodes[3]["System.Parent"] = 4
    with pytest.raises(ValueError, match="Cycle"):
        await sync.sync()
    nodes[3]["System.TeamProject"] = "Wrong"
    assert set(await sync.sync()) == {"6"}
    nodes[5]["System.TeamProject"] = "Wrong"
    with pytest.raises(ValueError, match="project"):
        await sync.sync()
    sync.client.fetch_work_items.side_effect = None
    sync.client.fetch_work_items.return_value = []
    with pytest.raises(ValueError, match="Incomplete"):
        await sync.sync()


@pytest.mark.asyncio
async def test_chroma_incremental_and_failure_preserve_published_index(tree, tmp_path):
    sync, nodes = tree
    settings = SimpleNamespace(
        requirement_index_directory=tmp_path, embedding_model="fake",
        azure_devops_org_url="https://example.org",
    )
    embeddings = MagicMock()
    embeddings.embed_documents.side_effect = lambda texts: [[1., 0.] for _ in texts]
    embeddings.embed_query.return_value = [1., 0.]
    index = RequirementIndex(settings, sync.source, chromadb.EphemeralClient(), embeddings)
    records = await sync.sync()
    assert index.publish(records) == 2
    nodes[4]["System.Title"] = "Moved"
    updated = await sync.sync(records)
    assert index.publish(updated, index.current()) == 1
    assert index.publish(updated, index.current()) == 0
    assert {r.requirement_id for r in index.search("stop", 10)} == {5, 6}
    previous = index.current()
    embeddings.embed_documents.side_effect = RuntimeError("offline")
    with pytest.raises(RuntimeError, match="offline"):
        index.publish(records)
    assert index.current() == previous
    assert index.publish({"5": updated["5"]}, previous) == 0
    assert index.search("stop", 10)[0].url == "https://example.org/Example/_workitems/edit/5"
    other = sync.source.model_copy(update={"project": "Other"})
    index = RequirementIndex(settings, other, index.client, embeddings)
    with pytest.raises(ValueError, match="configuration"):
        index.current()


@pytest.mark.parametrize("item_id,expected", [
    (5, "partially_covered"), (42, "inconclusive"),
])
def test_grounding_and_draft_context(item_id, expected, saved_evaluation):
    candidate = RequirementCandidate(
        requirement_id=5, state="New", revision=1, title="Start", project="Example", requirement_type="Requirement",
        url="https://example.org", hierarchy="Product", content="Stop the train",
    )
    decision = CoverageDecision(
        status="partially_covered", summary="Partial",
        requirements=[dict(requirement_id=item_id, justification="Before only")],
        gaps=[dict(description="While moving", recommendation="Clarify")],
    )
    report = RequirementCoverageAnalyzer.validate_decision(decision, [candidate])
    assert report.status == expected
    if report.requirements:
        assert report.requirements[0].evidence == candidate.content
    saved_evaluation.requirement_coverage = report
    context = build_context(saved_evaluation)
    assert ("DOC-REQ-5" in context.sources) == (expected == "partially_covered")
    assert bool(context.coverage_notes) == (expected == "partially_covered")


@pytest.mark.asyncio
async def test_retry_when_model_omits_gaps(monkeypatch):
    model = MagicMock()
    decisions = iter([
        CoverageDecision(status="not_covered", summary="Missing", requirements=[], gaps=gaps)
        for gaps in [[], [dict(description="During operation", recommendation="Review")]]
    ])
    model.return_value.with_structured_output.return_value = RunnableLambda(lambda _: next(decisions))
    monkeypatch.setattr("app.services.agent.requirement_coverage_analyzer.chat_model", model)
    candidate = RequirementCandidate(
        requirement_id=5, state="Done", revision=1, title="Start", project="Example",
        requirement_type="Requirement", url="https://example.org", hierarchy="Product",
        content="Block startup",
    )
    report = await RequirementCoverageAnalyzer().analyze("During operation", [candidate])
    assert report.status == "not_covered"
    assert report.gaps[0].description == "During operation"


@pytest.mark.asyncio
@pytest.mark.parametrize("offline", [True, False])
async def test_optional_check_persists_and_isolates_failure(
    sample_ticket, good_evaluation, saved_evaluation, offline
):
    sample_ticket.project = "Example"
    search = MagicMock()
    if offline:
        search.search.side_effect = FileNotFoundError()
    analyzer = AsyncMock()
    analyzer.analyze.return_value = RequirementCoverage(
        status="not_covered", summary="No match", requirements=[], candidates=[],
        gaps=[dict(description="Missing rule", recommendation="Review")],
    )
    repo = MagicMock()
    repo.save_evaluation.return_value = saved_evaluation
    service = TicketTriageService(
        AsyncMock(fetch_ticket=AsyncMock(return_value=sample_ticket)),
        AsyncMock(run_agent=AsyncMock(return_value=good_evaluation)),
        MagicMock(run_agent=MagicMock(return_value="Ticket")), repo,
        requirement_search=search, requirement_analyzer=analyzer,
    )
    await service.evaluate_ticket("5", check_requirements=True)
    assert search.search.call_args.args[0] == "Example"
    kwargs = repo.save_evaluation.call_args.kwargs
    assert kwargs["requested_checks"] == ["requirements"]
    assert kwargs["requirement_coverage"].status == ("inconclusive" if offline else "not_covered")


@pytest.mark.asyncio
async def test_stream_and_history_keep_empty_search_inconclusive(sample_ticket, good_evaluation):
    async def stream(*args, **kwargs):
        yield "Preview"
        yield good_evaluation

    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        repo = PostgreSQLEvaluationRepository(db)
        service = TicketTriageService(
            AsyncMock(fetch_ticket=AsyncMock(return_value=sample_ticket)),
            MagicMock(stream_evaluation=stream),
            MagicMock(run_agent=MagicMock(return_value="Ticket")), repo,
            requirement_search=MagicMock(search=MagicMock(return_value=[])),
            requirement_analyzer=RequirementCoverageAnalyzer(),
        )
        events = [event async for event in service.stream_evaluation("5", check_requirements=True)]
        assert ("preview", "Preview") in events
        assert events[-1][0] == "result"
        saved = repo.get_evaluation(events[-1][1].id)
        assert saved.requirement_coverage.status == "inconclusive"
        assert saved.requested_checks == ["requirements"]
        assert not saved.consulted_requirements

@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["covered", "not_covered", "overflow", "unrelated"])
async def test_context_limits_and_retry(monkeypatch, outcome):
    candidate = RequirementCandidate(
        requirement_id=5, state="Done", revision=1, title="Start", project="Example",
        requirement_type="Requirement", url="https://example.org", hierarchy="Product",
        content="Block startup",
    )
    prompts = []

    def invoke(prompt):
        prompts.append(prompt.to_string())
        if outcome == "unrelated":
            raise ResponseError("invalid model", 400)
        if len(prompts) == 1 or outcome == "overflow":
            raise ResponseError("the prompt is longer than the context length", 400)
        if outcome == "not_covered":
            return CoverageDecision(status=outcome, summary="Missing", requirements=[],
                                    gaps=[dict(description="Gap", recommendation="Review")])
        return CoverageDecision(status="covered", summary="Match", gaps=[],
                                requirements=[dict(requirement_id=5, justification="Match")])

    model = MagicMock()
    model.return_value.with_structured_output.return_value = RunnableLambda(invoke)
    monkeypatch.setattr("app.services.agent.requirement_coverage_analyzer.chat_model", model)
    ticket = json.dumps({"title": "Startup", "description": "á" * 100000,
                         "repro_steps": "Open door", "comments": ["log" * 50000, "Latest"]},
                        ensure_ascii=False) + "\nGlossary"
    analyzer = RequirementCoverageAnalyzer()
    if outcome == "unrelated":
        with pytest.raises(ResponseError):
            await analyzer.analyze(ticket, [candidate])
        return
    report = await analyzer.analyze(ticket, [candidate])
    assert report.status == ("covered" if outcome == "covered" else "inconclusive")
    assert report.candidates == [candidate]
    assert len(prompts) == (3 if outcome == "overflow" else 2)
    assert len(prompts[1].encode()) < len(prompts[0].encode()) < 32768
    for prompt in prompts:
        assert all(term in prompt for term in ("Startup", "Open door", "Latest", "Glossary", "Block startup"))
