from unittest.mock import AsyncMock, Mock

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
from app.schemas.requirement_design import RequirementContext, RequirementDraft, RequirementSet
from app.services.agent import requirement_recommender
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.requirement_service import RequirementService
from app.services.workspace_reader import WorkspaceReader


@pytest.fixture
def draft():
    return RequirementDraft(
        title="Atualizar mapa", statement="Após reconexão, o mapa deve exibir a posição atual.",
        category="Funcional", safety="Sim", safety_rationale="Risco potencial.",
        safety_evidence="Classificação não presente na fonte",
        rationale="Evitar posição desatualizada.", ticket_source="title", source_ids=[],
        parent=None, allocation=None, modes=[], business_rules=["Usar posição confirmada."],
        verification_methods=["Teste"], verification_strategy="Simular reconexão.",
        acceptance_criteria=["Após reconexão, a posição corresponde à última confirmação."],
        verification_organization=None, owner=None, priority=None, criticality=None,
        implementation_risk=None,
    )


def test_review_and_history(draft):
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(TicketEvaluation(id=1, ticket_id="42", ticket_title="Mapa · Req #12345", score=7,
                                feedback="ok", verdict="ok", consulted_requirements=[
                                    dict(collection="TWC", page=0, content="12345 Posição confirmada"),
                                    dict(collection="TWC", page=1, content="Outro cenário"),
                                ]))
        db.commit()
        repo = PostgreSQLEvaluationRepository(db)
        author, critic = AsyncMock(), AsyncMock()
        author.run_agent.return_value = RequirementSet(requirements=[draft], clarification_questions=[])
        revised = draft.model_copy(update={"title": "Mapa após reconexão", "source_ids": ["DOC-1"]})
        critic.run_agent.return_value = RequirementSet(requirements=[revised], clarification_questions=[])
        service = RequirementService(repo, author, critic)
        app = FastAPI()
        app.include_router(tickets.router)
        app.dependency_overrides[tickets._get_requirement_service] = lambda: service
        with TestClient(app) as client:
            path = "/tickets/evaluations/1/requirement-proposals"
            assert client.post(path.replace("/1/", "/2/")).status_code == 404
            result = client.post(path).json()
            assert result["artifact"]["language"] == "pt-BR" and result["artifact"]["version"]
            assert client.post(path).json() == result
        author.run_agent.assert_awaited_once()
        critic.run_agent.assert_awaited_once()
        sources = critic.run_agent.await_args.args[0].context.sources
        assert sources["DOC-1"] == "12345 Posição confirmada"
        assert "DOC-2" not in sources
        item = result["requirements"][0]
        assert item["identifier"] == "REQ-1-01"
        assert item["title"] == revised.title
        assert item["validation_status"] == "Pendente"
        assert item["safety"] == "A confirmar"
        assert repo.get_evaluation(1).requirement_proposals == result
        assert WorkspaceReader(db, "org", "project").overview()["items"][0]["has_requirements"]


@pytest.mark.parametrize("field,value", [
    ("verification_methods", []), ("acceptance_criteria", []),
    ("safety", "SIL4"), ("category", "Safety"), ("statement", " "),
])
def test_schema_rejects_incomplete_or_invalid_requirements(draft, field, value):
    with pytest.raises(ValidationError):
        RequirementDraft.model_validate({**draft.model_dump(), field: value})


async def test_unknown_document_not_saved(draft, saved_evaluation):
    repo = Mock()
    repo.get_evaluation.return_value = saved_evaluation
    author, critic = AsyncMock(), AsyncMock()
    draft.source_ids = ["DOC-99"]
    author.run_agent.return_value = critic.run_agent.return_value = RequirementSet(
        requirements=[draft], clarification_questions=[]
    )
    with pytest.raises(ValueError, match="fonte"):
        await RequirementService(repo, author, critic).recommend(1)
    repo.save_requirement_proposals.assert_not_called()


async def test_model_can_only_cite_available_sources(monkeypatch, draft):
    model = Mock()
    model.with_structured_output.return_value = RunnableLambda(
        lambda _: {"requirements": [draft.model_dump()], "clarification_questions": []}
    )
    monkeypatch.setattr(requirement_recommender, "chat_model", Mock(return_value=model))
    agent = requirement_recommender.RequirementRecommender()
    context = RequirementContext(sources={"title": "Mapa", "DOC-2": "Documento"})
    result = await agent.run_agent(context)
    assert result.requirements == [draft]
    properties = model.with_structured_output.call_args.args[0]["$defs"]["RequirementDraft"]["properties"]
    assert properties["ticket_source"]["enum"] == ["title"]
    assert properties["source_ids"]["items"]["enum"] == ["title", "DOC-2"]
    assert (await agent.run_agent(RequirementContext(sources={}))).clarification_questions
    model.with_structured_output.assert_called_once()


@pytest.mark.parametrize("conflict,persistent", [(False, False), (True, False), (True, True)])
async def test_duplicate_proposals(monkeypatch, draft, conflict, persistent):
    original = draft.model_dump()
    duplicate = {**original, "statement": f" {draft.statement.upper()} "}
    if conflict:
        duplicate["safety"] = "Não"
    other = {**original, "statement": "O mapa deve indicar a perda de conexão."}
    prompts = []

    def respond(prompt):
        prompts.append(prompt.to_string())
        items = [original, duplicate, other] if len(prompts) == 1 or persistent else [original, other]
        return {"requirements": items, "clarification_questions": ["Qual é o prazo?"]}

    model = Mock()
    model.with_structured_output.return_value = RunnableLambda(respond)
    monkeypatch.setattr(requirement_recommender, "chat_model", Mock(return_value=model))
    agent = requirement_recommender.RequirementRecommender()
    context = RequirementContext(sources={"title": "Mapa"})
    if persistent:
        with pytest.raises(ValueError, match="divergentes"):
            await agent.run_agent(context)
    else:
        result = await agent.run_agent(context)
        assert result.requirements == [draft, RequirementDraft.model_validate(other)]
        assert result.clarification_questions == ["Qual é o prazo?"]
    assert len(prompts) == (2 if conflict else 1)
    if conflict:
        assert "dados divergentes" in prompts[1]


def test_final_set_still_rejects_duplicates(draft):
    with pytest.raises(ValidationError, match="repetidos"):
        RequirementSet(requirements=[draft, draft], clarification_questions=[])


def test_questions_required_for_empty_result():
    with pytest.raises(ValidationError):
        RequirementSet(requirements=[], clarification_questions=[])
    assert not RequirementSet(requirements=[], clarification_questions=["Qual é a condição?"]).requirements
