import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import chromadb
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import knowledge
from app.database.models import BackgroundJob, KnowledgeSettings
from app.schemas.knowledge import KnowledgePolicy, SyncRequest
from app.services.agent.rag import document_sync
from app.services.agent.rag.test_case_index import (
    TestCaseDocumentBuilder as Builder, TestCaseIndex as CaseIndex,
)
from app.services.job_repository import JobRepository, QueueConflict
from app.services.job_worker import JobWorker
from app.services.knowledge_sync import KnowledgeSync


@pytest.fixture
def repository():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    for model in (KnowledgeSettings, BackgroundJob):
        model.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    return JobRepository(sessions, SimpleNamespace(azure_devops_org_url="org", azure_devops_project="RUMO"))


def test_queue_scope_cancellation_and_duplicate_protection(repository):
    app = FastAPI()
    app.include_router(knowledge.router)
    app.dependency_overrides[knowledge.get_jobs] = lambda: repository
    other = JobRepository(repository.sessions, SimpleNamespace(azure_devops_org_url="org", azure_devops_project="B"))
    with TestClient(app) as client:
        response = client.post("/knowledge/jobs", json={"source": "all"})
        assert response.status_code == 202
        assert client.post("/knowledge/jobs", json={"source": "tests"}).status_code == 409
        assert client.post("/knowledge/jobs", json={"source": "other"}).status_code == 422
        assert client.put("/knowledge/settings", json={"sources": ["tests"]}).status_code == 422
        assert not other.cancel(response.json()["id"])
        assert not other.history()
        assert client.delete("/knowledge/jobs/1").status_code == 204
        assert client.get("/knowledge/jobs").json()[0]["status"] == "cancelled"
        assert client.delete("/knowledge/jobs/1").status_code == 409
        assert repository.claim() is None


def test_due_schedule_and_worker_recovery(repository):
    policy = KnowledgePolicy(sources=["requirements"], interval_hours=12)
    repository.configure(policy)
    assert repository.settings()[1]
    with repository.sessions.begin() as db:
        db.get(KnowledgeSettings, repository.scope).next_run = datetime.now(UTC) - timedelta(days=1)
    job, saved = repository.claim()
    assert saved == policy and job.trigger == "schedule"
    assert not repository.cancel(job.id)
    assert repository.claim() is None
    assert repository.history()[0].status == "failed"
    repository.configure(KnowledgePolicy(sources=["requirements"]))
    assert repository.settings()[1] is None
    with pytest.raises(QueueConflict):
        repository.enqueue(SyncRequest(source="tests"))


def test_worker_keeps_partial_results_and_runs_glossary_once(repository):
    repository.configure(KnowledgePolicy(
        sources=["requirements", "documents"], discover_after_sync=True
    ))
    repository.enqueue(SyncRequest(source="all"))
    handler = KnowledgeSync(None, None, None)

    async def run(source, mode, policy, batch):
        if source == "documents":
            raise RuntimeError("sensitive failure text")
        batch(1, 3)
        return {"count": 1}

    handler._run = AsyncMock(side_effect=run)
    JobWorker(repository, handler).tick()
    job, = repository.history()
    assert job.status == "partial" and job.progress == 100
    assert job.results["requirements"]["count"] == 1
    assert "sensitive" not in job.error
    assert [call.args[0] for call in handler._run.await_args_list] == [
        "requirements", "documents", "glossary"
    ]


def test_failed_sync_does_not_trigger_discovery(repository):
    repository.configure(KnowledgePolicy(sources=["tests"], plan_id=10, suites={"A": "Suite"},
                                          discover_after_sync=True))
    repository.enqueue(SyncRequest(source="all"))
    handler = KnowledgeSync(None, None, None)
    handler._run = AsyncMock(side_effect=FileNotFoundError)
    JobWorker(repository, handler).tick()
    assert repository.history()[0].status == "failed"
    handler._run.assert_awaited_once()


def test_document_publication_is_atomic_and_skips_unchanged(tmp_path, monkeypatch):
    cfg = SimpleNamespace(
        azure_devops_org_url="org", azure_devops_project="A", embedding_model="fake",
        knowledge_pdf_directory=str(tmp_path), glossary_pdf_collections={"A": ["pdf-alpha", "pdf-beta"]},
    )
    loader = MagicMock()
    monkeypatch.setattr(document_sync, "PDFDocumentLoaderRAGService", loader)
    for name in ["Alpha", "Beta"]:
        (tmp_path / f"{name}.pdf").write_bytes(b"first")
    result = document_sync.sync_documents(cfg, "full", MagicMock())
    assert result["changed"] == 2
    active = document_sync.published_documents(cfg)
    assert document_sync.sync_documents(cfg, "incremental", MagicMock())["changed"] == 0
    (tmp_path / "Beta.pdf").write_bytes(b"second")
    loader.return_value.load_and_process_document.side_effect = RuntimeError()
    with pytest.raises(RuntimeError):
        document_sync.sync_documents(cfg, "incremental", MagicMock())
    assert document_sync.published_documents(cfg) == active


def test_incremental_case_index_copies_only_identical_text(tmp_path):
    client = chromadb.EphemeralClient()
    path = tmp_path / "manifest.json"
    builder = Builder("https://example.org", "A")
    index = CaseIndex(None, path, builder)
    original = client.get_or_create_collection("original-tests")
    cases = [dict(id=i, title=f"Title {i}", products=["A"], suite_ids=[3]) for i in [1, 2]]
    original.upsert(ids=["1", "3"], documents=[builder.build(cases[0], 1)[0], "old"],
                    embeddings=[[0., 1.], [1., 0.]])
    snapshot = {"plan_id": 1, "cases": cases, "synced_at": "2026-01-01"}
    embeddings = MagicMock()
    embeddings.embed_documents.return_value = [[1., 0.]]
    generated = index.incremental(snapshot, client, embeddings, {"collection": original.name}, MagicMock())
    assert generated == 1
    active = json.loads(path.read_bytes())
    collection = client.get_collection(active["collection"])
    assert set(collection.get()["ids"]) == {"1", "2"}
    cases[0]["title"] = "Modified"
    embeddings.embed_documents.side_effect = RuntimeError()
    with pytest.raises(RuntimeError):
        index.incremental(snapshot, client, embeddings, active, MagicMock())
    assert json.loads(path.read_bytes()) == active
