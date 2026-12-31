import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.models import TicketEvaluation
from app.i18n import language
from app.schemas.batch import BatchRequest, BatchTicket
from app.schemas.requirement_coverage import RequirementCoverage
from app.schemas.ticket import AIEvaluationResult, TicketData
from app.services.analysis_planner import AnalysisPlanner, SkipEvaluation, plan
from app.services.analysis_versions import _key, _snapshot
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.ticket_service import TicketTriageService


def test_ignore_publication_time_and_collection(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(dict(synced_at="yesterday", collection="old", records=[1])))
    first = _snapshot(_key(path))
    path.write_text(json.dumps(dict(synced_at="today", collection="new", records=[1])))
    assert first == _snapshot(_key(path))
    path.write_text(json.dumps(dict(synced_at="today", collection="new", records=[1, 2])))
    assert first != _snapshot(_key(path))


def test_modes_and_degraded_results():
    deps = {"quality": {"model": "one"}, "requirements": {"source": "a"}}
    previous = SimpleNamespace(id=1, analysis_metadata={"dependencies": deps, "revision": 1,
                                                        "retryable": ["requirements"]})
    assert plan(1, 1, None, deps, "pending").execute
    assert not plan(1, 1, None, deps, "stale").execute
    assert not plan(1, 1, previous, deps, "pending").execute
    assert plan(1, 1, previous, deps, "stale").reuse == ["quality"]
    assert not plan(1, 2, previous, deps, "incremental").reuse
    assert not plan(1, 1, previous, deps, "full").reuse
    previous.analysis_metadata = None
    assert plan(1, 1, previous, deps, "incremental").status == "stale"


@pytest.mark.asyncio
async def test_incremental_pipeline(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    TicketEvaluation.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    cfg = SimpleNamespace(azure_devops_org_url="org", azure_devops_project="Example")
    planner = AnalysisPlanner(sessions, cfg, "", "model")
    versions = {"quality": {"model": "one"}, "requirements": {"source": "a"}}
    monkeypatch.setattr("app.services.analysis_planner.versions", lambda *args: versions)
    ticket = TicketData(ticket_id="5", title="Test", project="Example", revision=1)
    quality = AsyncMock()
    quality.run_agent.return_value = AIEvaluationResult(score=7, feedback="OK", verdict="OK")
    summary = MagicMock()
    summary.run_agent.return_value = "Test"
    analyzer = AsyncMock()
    analyzer.analyze.return_value = RequirementCoverage(
        status="inconclusive", summary="Ambiguous", requirements=[], gaps=[], candidates=[]
    )
    scenarios = AsyncMock()
    scenarios.analyze_ticket.return_value = MagicMock(
        links=[], results=[], model_dump=MagicMock(return_value={"results":[]})
    )
    with sessions() as db:
        service = TicketTriageService(
            AsyncMock(fetch_ticket=AsyncMock(return_value=ticket)), quality, summary,
            PostgreSQLEvaluationRepository(db), planner=planner, scenarios=scenarios,
            requirement_search=MagicMock(search=MagicMock(return_value=[])), requirement_analyzer=analyzer,
        )

        async def run(mode="incremental"):
            return await service.evaluate_ticket("5", check_requirements=True, mode=mode)

        with pytest.raises(SkipEvaluation):
            await run("stale")
        first = await run()
        assert (await run()).id == first.id
        subset = await service.evaluate_ticket("5", mode="incremental")
        assert subset.id == first.id and subset.requirement_coverage is None
        assert set(subset.artifacts) == set(subset.analysis_metadata["artifacts"]) == {"quality"}
        assert db.query(TicketEvaluation).count() == 1
        with pytest.raises(SkipEvaluation):
            await run("pending")
        assert not planner.preview([BatchTicket(id=5, title="T", revision=1, state="", type="Bug")],
                                   BatchRequest(ids=[5], mode="incremental",
                                   checks={"check_test_cases": False}))[0].execute
        versions["requirements"] = {"source": "b"}
        token = language.set("en-US")
        try:
            updated = await run()
        finally:
            language.reset(token)
        assert updated.artifacts["quality"] == first.artifacts["quality"]
        assert updated.artifacts["quality"].language == "pt-BR"
        assert updated.artifacts["requirements"].language == "en-US"
        assert first.artifacts["requirements"].version != updated.artifacts["requirements"].version
        assert (await run()).artifacts == updated.artifacts
        assert updated.id != first.id
        assert updated.analysis_metadata["reused"] == ["quality"]
        assert analyzer.analyze.await_count == 2
        assert quality.run_agent.await_count == summary.run_agent.call_count == 1
        ticket.comments = ["New comment"]
        analyzer.analyze.side_effect = RuntimeError()
        failed = await run()
        assert failed.analysis_metadata["retryable"] == ["requirements"]
        analyzer.analyze.side_effect = None
        assert (await run()).analysis_metadata["reused"] == ["quality"]
        assert quality.run_agent.await_count == 2
        versions["scenarios"] = {"source":"s1"}
        scoped = await service.evaluate_ticket("5", mode="incremental", check_scenarios=True)
        assert db.get(TicketEvaluation, scoped.id).scenario_report == {"results":[]}
        assert (await service.evaluate_ticket("5", mode="incremental", check_scenarios=True)).id == scoped.id
        scenarios.analyze_ticket.assert_awaited_once()
        cfg.azure_devops_org_url = "other"
        assert not AnalysisPlanner(sessions, cfg, "", "model")._latest(["5"])
