from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import BackgroundJob, TicketEvaluation
from app.i18n import language
from app.schemas.batch import BatchRequest
from app.schemas.ticket import AIEvaluationResult, TicketData
from app.services.analysis_planner import AnalysisPlanner
from app.services.analysis_versions import artifact_metadata, evaluation_metadata, versions
from app.services.batch_analysis import BatchAnalysis
from app.services.batch_repository import BatchRepository
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.workspace_reader import WorkspaceReader


def test_language_switch_does_not_invalidate_quality():
    cfg = SimpleNamespace(use_local_models=False, summary_images_enabled=False)
    original = versions(cfg, "terms", "model", ["quality"])
    token = language.set("en-US")
    try:
        assert versions(cfg, "terms", "model", ["quality"]) == original
    finally:
        language.reset(token)


def test_legacy_reuse_does_not_invent_origin():
    metadata = {"reused": ["quality", "requirements"], "analysis_language": None}
    saved = evaluation_metadata(metadata, object(), object(), object(), "{}")
    assert saved["analysis_language"] is None
    assert set(saved["artifacts"]) == {"test_cases", "existing_defects"}
    assert saved["artifacts"]["test_cases"] == artifact_metadata("test_cases").model_dump()


@pytest.fixture
def sessions():
    engine = create_engine("sqlite://")
    BackgroundJob.__table__.create(engine)
    TicketEvaluation.__table__.create(engine)
    return sessionmaker(bind=engine)


def test_worker_restores_language_after_failure_and_retry(sessions):
    repo = BatchRepository(sessions, "org/project")
    token = language.set("en-US")
    try:
        job = repo.enqueue(BatchRequest(ids=[1]))
    finally:
        language.reset(token)
    assert job.analysis_language == "en-US"
    repo.control(job.id, "pause")
    repo.control(job.id, "resume")
    calls = []

    async def evaluate(ticket, **checks):
        calls.append(language.get())
        if len(calls) == 1:
            raise ValueError()
        return SimpleNamespace(id=1, ticket_id=ticket, original_ticket=SimpleNamespace(project="project"))

    worker = BatchAnalysis(repo, lambda db: SimpleNamespace(evaluate_ticket=evaluate))
    worker.process_next()
    assert language.get() == "pt-BR"
    repo.control(job.id, "retry")
    worker.process_next()
    assert language.get() == "pt-BR"
    assert calls == ["en-US", "en-US"]
    assert repo.history()[0].status == "succeeded"


def test_legacy_production_batch_uses_portuguese(sessions):
    repo = BatchRepository(sessions, "org/project")
    job = repo.enqueue(BatchRequest(ids=[1], purpose="production"))
    with sessions.begin() as db:
        db.get(BackgroundJob, job.id).payload = job.payload.model_dump()
    assert repo.history()[0].analysis_language is None
    calls = []

    async def audit(*args):
        calls.append(language.get())
        return {"audit_id": 1}

    token = language.set("en-US")
    try:
        BatchAnalysis(repo, None, lambda: SimpleNamespace(audit=audit)).process_next()
        assert calls == ["pt-BR"]
        assert language.get() == "en-US"
    finally:
        language.reset(token)


def test_quality_language_survives_incremental_reuse(sessions, monkeypatch):
    cfg = SimpleNamespace(azure_devops_org_url="org", azure_devops_project="project")
    planner = AnalysisPlanner(sessions, cfg, "", "model")
    versions = {"quality": {"model": "one"}, "requirements": {"source": "a"}}
    monkeypatch.setattr("app.services.analysis_planner.versions", lambda *args: versions)
    source = TicketData(ticket_id="1", title="Example", project="project", revision=1)
    result = AIEvaluationResult(score=8, feedback="Good", verdict="OK")
    with sessions() as db:
        repo = PostgreSQLEvaluationRepository(db)
        metadata, _ = planner.prepare(source, list(versions), "full")
        token = language.set("en-US")
        try:
            first = repo.save_evaluation(source, result, analysis_metadata=metadata)
        finally:
            language.reset(token)
        assert first.analysis_language == "en-US"
        versions["requirements"] = {"source": "b"}
        metadata, _ = planner.prepare(source, list(versions), "incremental")
        assert metadata["reused"] == ["quality"]
        second = repo.save_evaluation(source, result, analysis_metadata=metadata)
        assert second.analysis_language == "en-US"
        db.get(TicketEvaluation, first.id).analysis_metadata = None
        db.commit()
        assert repo.get_evaluation(first.id).analysis_language is None
        assert repo.get_evaluation(first.id).artifacts == {}
        rows = WorkspaceReader(db, "org", "project").overview()["items"]
        assert [row["analysis_language"] for row in rows] == ["en-US", None]
