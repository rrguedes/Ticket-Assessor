import asyncio
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import BackgroundJob, TicketEvaluation
from app.schemas.ticket import AIEvaluationResult, TicketData
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.schemas.batch import BatchFilters, BatchRequest
from app.services.batch_analysis import BatchAnalysis
from app.services.batch_query import BatchQuery
from app.services.batch_repository import BatchRepository
from app.services.job_repository import QueueConflict


@pytest.fixture
def repo():
    engine = create_engine("sqlite://")
    BackgroundJob.__table__.create(engine)
    return BatchRepository(sessionmaker(bind=engine), "org/project")


def test_controls_and_recovery(repo):
    job = repo.enqueue(BatchRequest(ids=[5, 5, 6]))
    assert job.payload.ids == [5, 6]
    other = BatchRepository(repo.sessions, "org/other")
    assert other.history() == []
    with pytest.raises(QueueConflict):
        other.control(job.id, "cancel")
    assert repo.claim().stage == "5"
    assert repo.claim().stage == "5"
    assert repo.control(job.id, "pause").status == "pausing"
    assert repo.claim() is None
    assert repo.control(job.id, "resume").status == "queued"
    claim = repo.claim()
    repo.control(job.id, "cancel")
    with repo.sessions.begin() as db:
        repo.complete(db, claim, {"evaluation_id": 80})
    assert repo.claim() is None
    assert repo.history()[0].status == "cancelled"
    assert repo.history()[0].progress == 50


def test_worker_skips_saved_and_retries_failures(repo):
    job = repo.enqueue(BatchRequest(ids=[1, 2, 3]))
    calls = []

    async def evaluate(ticket, **checks):
        assert checks["check_requirements"]
        calls.append(ticket)
        if calls == ["1", "2"]:
            raise RuntimeError("private")
        return SimpleNamespace(id=int(ticket), ticket_id=ticket,
                               original_ticket=SimpleNamespace(project="project"))

    worker = BatchAnalysis(repo, lambda db: SimpleNamespace(evaluate_ticket=evaluate))
    worker.process_next()
    repo.control(job.id, "pause")
    worker.process_next()
    assert calls == ["1"]
    repo.control(job.id, "resume")
    worker.process_next()
    worker.process_next()
    assert repo.history()[0].status == "partial"
    repo.control(job.id, "retry")
    worker.process_next()
    assert calls == ["1", "2", "3", "2"]
    assert repo.history()[0].status == "succeeded"


def test_evaluation_and_checkpoint_commit_together(repo):
    with repo.sessions() as db:
        TicketEvaluation.__table__.create(db.get_bind())

    def factory(db):
        async def evaluate(ticket, **checks):
            source = TicketData(ticket_id=ticket, title="Example",
                                project="other" if ticket == "1" else "project")
            return PostgreSQLEvaluationRepository(db, commit_evaluation=False).save_evaluation(
                source, AIEvaluationResult(score=8, feedback="OK", verdict="OK")
            )
        return SimpleNamespace(evaluate_ticket=evaluate)

    repo.enqueue(BatchRequest(ids=[1, 2]))
    worker = BatchAnalysis(repo, factory)
    worker.process_next()
    worker.process_next()
    with repo.sessions() as db:
        saved = db.query(TicketEvaluation).one()
        assert saved.ticket_id == "2"
        assert repo.history()[0].results["2"].evaluation_id == saved.id


def test_classification_paths():
    from app.services.azure_devops import _classification_paths

    assert _classification_paths({}) == []
    assert _classification_paths({"name": "Example", "children": [
        {"name": "Team", "children": [{"name": "Sprint"}]}
    ]}) == ["Example", r"Example\Team", r"Example\Team\Sprint"]


def test_filters_and_scope():
    class Source:
        async def query_work_item_ids(self, project, where):
            assert project == "Example"
            assert "@project" in where and "O''Neil" in where
            assert "IN ('Bug','Defect')" in where and "@Today - 7" in where
            return [1, 2]

        async def fetch_work_items(self, project, ids, **options):
            assert not options["include_comments"]
            return [{"id": i, "fields": {"System.TeamProject": name}}
                    for i, name in enumerate(["EXAMPLE", "Other"], 1)]

    found = asyncio.run(BatchQuery(Source(), "Example").search(
        BatchFilters(assigned_to="O'Neil", types="Bug, Defect", changed_days=7)
    ))
    assert [item.id for item in found] == [1]
