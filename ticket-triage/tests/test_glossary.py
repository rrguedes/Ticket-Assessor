from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import glossary
from app.database.models import GlossaryTerm
from app.schemas.glossary import Decision, Definition, Extraction, NewTerm, Proposal
from app.services.agent.rag.glossary_source import candidates
from app.services.glossary_repository import GlossaryConflict, GlossaryRepository
from app.services.glossary_service import GlossaryService, documented_name
from app.services.ticket_service import TicketTriageService


@pytest.fixture
def repositories():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    GlossaryTerm.__table__.create(engine)
    sessions = sessionmaker(bind=engine)

    def repository(project="RUMO", org="https://example.org/org"):
        return GlossaryRepository(sessions, SimpleNamespace(
            azure_devops_project=project, azure_devops_org_url=org
        ))
    return repository


def publish(service, term, definition, scope="project"):
    draft = Definition(definition=definition, full_name="Road Signal",
                       aliases=["Signal box"], translations=["Sinal de via"], related=["Train"])
    item, = service.create([NewTerm(term=term, scope=scope, draft=draft)])
    return service.decide(item.id, Decision(action="approve", revision=item.revision, draft=draft))


def test_scopes_aliases_and_review(repositories):
    repo = repositories()
    service = GlossaryService(repo, MagicMock(), AsyncMock())
    publish(service, "XYZ", "Shared definition", "global")
    local = publish(service, "XYZ", "Local definition")
    vocab = repo.vocabulary()
    assert "Local definition" in vocab.context("sinal de via")
    assert "Shared definition" not in vocab.context("XYZ")
    assert "Shared definition" in repositories("Other").vocabulary().context("XYZ")
    assert not repositories(org="other").entries()
    assert not vocab.context("XYZ", "Other")
    assert not vocab.context("XYZ123")
    assert "Road Signal" in vocab.expand("xyz")
    assert "Train" not in vocab.expand("XYZ")
    changed = service.decide(local.id, Decision(
        action="edit", revision=local.revision, draft=Definition(definition="Unverified")
    ))
    assert changed.status == "review"
    assert "Unverified" not in repo.vocabulary().context("XYZ")
    assert "Local definition" in repo.vocabulary().context("XYZ")
    with pytest.raises(GlossaryConflict):
        service.decide(local.id, Decision(action="retire", revision=local.revision))
    reverted = service.decide(local.id, Decision(action="reject", revision=changed.revision))
    assert reverted.draft == local.draft
    service.decide(local.id, Decision(action="retire", revision=reverted.revision))
    assert "Shared definition" in repo.vocabulary().context("XYZ")


@pytest.mark.asyncio
async def test_incremental_discovery_preserves_publication(repositories):
    repo = repositories()
    source = MagicMock()
    agent = AsyncMock()
    agent.run_agent.return_value = Proposal(
        full_name="Invented name", definition="Definition", category="Device",
        aliases=["XYZ", "Imaginary"], translations=[], related=[], uncertainty="", confidence="high"
    )
    docs = [("test", "test #1", "XYZ must stop. XYZ is active.")]
    source.scan.return_value = candidates(docs)
    service = GlossaryService(repo, source, agent)
    item, = await service.discover(Extraction())
    assert item.status == "proposed" and not item.draft.full_name
    assert item.draft.aliases == [] and item.confidence == "low"
    assert not repo.vocabulary().context("XYZ")
    service.decide(item.id, Decision(action="approve", revision=1, draft=item.draft))
    assert not await service.discover(Extraction())
    source.scan.return_value = candidates(docs + [("requirement", "requirement #3", "Use XYZ")])
    agent.run_agent.return_value.definition = "Changed"
    revision, = await service.discover(Extraction())
    assert revision.status == "review"
    assert revision.counts == {"test": 2, "requirement": 1}
    assert revision.published.definition == "Definition"
    assert not await service.discover(Extraction())
    assert agent.run_agent.await_count == 2


def test_pdf_expansion_and_origin_diversity():
    docs = [("test", f"test #{i}", "ABC appeared") for i in range(8)]
    docs.append(("pdf", "pdf-test p. 2", "AAA: Device ABC: Actual Brake Control BBB: Relay"))
    term, = candidates(docs, "ABC")
    assert documented_name(term) == "Actual Brake Control"
    assert term.counts["pdf"] == 1
    assert not candidates([("test", "test #1", "ABC123")], "ABC")


def test_api_import_conflict_and_publish(repositories):
    app = FastAPI()
    app.include_router(glossary.router)
    repo = repositories()
    app.dependency_overrides[glossary.get_service] = lambda: GlossaryService(repo, MagicMock(), AsyncMock())
    with TestClient(app) as client:
        term = {"term": "ABC", "draft": {"definition": "Example"}}
        created = client.post("/glossary", json=[term])
        assert created.status_code == 200
        assert client.post("/glossary", json=[{"term":"XYZ","draft":{}}, term]).status_code == 409
        assert len(client.get("/glossary").json()["entries"]) == 1
        assert client.put("/glossary/1", json={"revision":1,"action":"approve","draft":{}}).status_code == 422
        approved = client.put("/glossary/1", json={"revision":1,"action":"approve","draft":term["draft"]})
        assert approved.json()["published"]["definition"] == "Example"
        assert client.put("/glossary/1", json={"revision":1,"action":"retire"}).status_code == 409


@pytest.mark.asyncio
async def test_evaluation_uses_only_approved_terms(repositories, sample_ticket, saved_evaluation, good_evaluation):
    repo = repositories()
    service = GlossaryService(repo, MagicMock(), AsyncMock())
    publish(service, "XYZ", "Approved definition")
    service.create([NewTerm(term="ABC", draft=Definition(definition="Not approved"))])
    ticket = sample_ticket.model_copy(update={"title": "XYZ ABC", "project": "RUMO"})
    evaluator = AsyncMock(run_agent=AsyncMock(return_value=good_evaluation))
    search = MagicMock(search=MagicMock(return_value=[]))
    triage = TicketTriageService(
        AsyncMock(fetch_ticket=AsyncMock(return_value=ticket)), evaluator,
        MagicMock(run_agent=MagicMock(return_value="XYZ ABC")),
        MagicMock(save_evaluation=MagicMock(return_value=saved_evaluation)),
        requirements_retriever=search, vocabulary=repo.vocabulary()
    )
    await triage.evaluate_ticket("123", check_documents=True)
    assert "Road Signal" in search.search.call_args.args[0]
    context = evaluator.run_agent.await_args.args[0]
    assert "Approved definition" in context and "Not approved" not in context
    assert ticket.title == "XYZ ABC"
