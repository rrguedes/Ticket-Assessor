from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes import tickets
from app.database.connection import Base
from app.database.models import TicketEvaluation
from app.i18n import language
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.workspace_reader import WorkspaceReader
from app.schemas.test_design import CaseProposals, ReviewReport
from app.services.additional_coverage import AdditionalCoverageService
from app.services.agent import test_case_recommender as generator
from app.services.agent import test_case_reviewer as reviewer


def mock_repository():
    repository = Mock()
    repository.save_case_proposals.side_effect = lambda _, report: report
    return repository


def proposals():
    return CaseProposals(
        cases=[dict(
            title="Recusar senha inválida", objective="Validar autenticação",
            preconditions=["Conta ativa"],
            steps=[dict(test_step=1, step_action="Enviar senha inválida",
                        step_expected="Acesso negado")],
        )],
        clarification_questions=[], rationale="Regressão do ticket",
    )


def test_only_agent_outputs_restart_numbering_per_case():
    payload = proposals().model_dump()
    case = payload["cases"][0]
    case["steps"][0]["test_step"] = 7
    payload["cases"].append({**case, "title": "Outro cenário"})
    result = CaseProposals.model_validate(payload, context={"agent_output": True})
    assert [item.steps[0].test_step for item in result.cases] == [1, 1]
    with pytest.raises(ValidationError, match="consecutivos"):
        CaseProposals.model_validate(payload)


async def test_agents_share_evidence_and_proposal(saved_evaluation, monkeypatch):
    repository = mock_repository()
    repository.get_evaluation.return_value = saved_evaluation
    inputs = []

    def respond(prompt):
        inputs.append(prompt.messages[1].content)
        if len(inputs) == 1:
            proposal = proposals().model_dump()
            steps = proposal["cases"][0]["steps"]
            del steps[0]["test_step"]
            steps.append(dict(step_action="Verificar sessão", step_expected="Sessão encerrada"))
            return proposal
        revised = proposals().cases[0]
        revised.steps[0].step_expected = "A sessão permanece encerrada."
        row = revised.model_dump()
        row["steps"][0]["test_step"] = 4
        row["steps"].append(dict(step_action="Consultar log", step_expected="Falha registrada"))
        return {"reviews": [dict(case_number=1, revised_case=row)]}

    model = Mock()
    model.with_structured_output.return_value = RunnableLambda(respond)
    for module in (generator, reviewer):
        monkeypatch.setattr(module, "chat_model", Mock(return_value=model))
    service = AdditionalCoverageService(
        repository, generator.TestCaseRecommender(), reviewer.TestCaseReviewer()
    )
    result = await service.recommend(saved_evaluation.id)
    assert len(inputs) == 2
    assert "test_step" not in inputs[1]
    for call in model.with_structured_output.call_args_list:
        assert "test_step" not in str(call.args[0])
    assert [(step.test_step, step.step_action) for step in result.proposals.cases[0].steps] == [
        (1, "Enviar senha inválida"), (2, "Consultar log")
    ]
    assert all(saved_evaluation.ticket_title in text for text in inputs)
    assert "Recusar senha inválida" in inputs[1]
    assert '"case_number": 1' in inputs[1]
    assert result.proposals.cases[0].steps[0].step_expected == "A sessão permanece encerrada."
    assert result.proposals.rationale == proposals().rationale


async def test_skip_unnecessary_calls(saved_evaluation):
    repository = mock_repository()
    author, critic = AsyncMock(), AsyncMock()
    service = AdditionalCoverageService(repository, author, critic)
    repository.get_evaluation.return_value = None
    assert await service.recommend(1) is None
    author.run_agent.assert_not_awaited()
    repository.get_evaluation.return_value = saved_evaluation
    author.run_agent.return_value = CaseProposals(
        cases=[], clarification_questions=["Qual a regra?"], rationale="Faltam dados"
    )
    assert (await service.recommend(1)).proposals == author.run_agent.return_value
    critic.run_agent.assert_not_awaited()


async def test_single_review_with_ticket_id_needs_no_retry(saved_evaluation):
    repository = mock_repository()
    repository.get_evaluation.return_value = saved_evaluation.model_copy(
        update={"ticket_id": "784195"}
    )
    author, critic = AsyncMock(), AsyncMock()
    author.run_agent.return_value = proposals()
    critic.run_agent.return_value = ReviewReport(reviews=[
        dict(case_number=784195, revised_case=None)
    ])
    result = await AdditionalCoverageService(repository, author, critic).recommend(1)
    assert result.ticket_id == "784195"
    assert result.proposals == proposals()
    critic.run_agent.assert_awaited_once()


@pytest.mark.parametrize("numbers", [[], [2, 3], [1, 1]])
async def test_reject_mismatched_reviews(saved_evaluation, numbers):
    repository = mock_repository()
    repository.get_evaluation.return_value = saved_evaluation
    author, critic = AsyncMock(), AsyncMock()
    author.run_agent.return_value = proposals()
    critic.run_agent.return_value = ReviewReport(reviews=[
        dict(case_number=n, revised_case=None) for n in numbers
    ])
    result = await AdditionalCoverageService(repository, author, critic).recommend(1)
    assert result.unreviewed_cases == [1]
    assert result.proposals == proposals()
    assert critic.run_agent.await_count == 2


async def test_partial_invalid_review_and_failed_retry(saved_evaluation, monkeypatch):
    repository = mock_repository()
    repository.get_evaluation.return_value = saved_evaluation
    author = AsyncMock()
    draft = proposals()
    second = draft.cases[0].model_copy(update={"title": "Bloquear conta"})
    draft.cases.append(second)
    author.run_agent.return_value = draft
    revised = draft.cases[0].model_dump()
    revised["title"] = "Recusar credenciais inválidas"
    invalid = second.model_dump()
    invalid["steps"][0]["step_expected"] = ""
    prompts = []

    def respond(prompt):
        prompts.append(prompt.messages[1].content)
        if len(prompts) > 1:
            raise OutputParserException("JSON inválido")
        return {"reviews": [
            {"case_number": 1, "revised_case": revised},
            {"case_number": 2, "revised_case": invalid},
        ]}

    model = Mock()
    model.with_structured_output.return_value = RunnableLambda(respond)
    monkeypatch.setattr(reviewer, "chat_model", Mock(return_value=model))
    service = AdditionalCoverageService(repository, author, reviewer.TestCaseReviewer())
    result = await service.recommend(1)
    assert len(prompts) == 2
    assert second.title in prompts[1] and draft.cases[0].title not in prompts[1]
    assert result.proposals.cases[0].title == revised["title"]
    assert result.proposals.cases[1] == second
    assert result.unreviewed_cases == [2]


async def test_excess_reviews_and_missing_steps(saved_evaluation, monkeypatch):
    repository = mock_repository()
    repository.get_evaluation.return_value = saved_evaluation
    author = AsyncMock()
    draft = proposals()
    draft.cases.append(draft.cases[0].model_copy(update={"title": "Bloquear conta"}))
    author.run_agent.return_value = draft
    incomplete = draft.cases[1].model_dump(exclude={"steps"})
    rows = [
        {"case_number": 1, "revised_case": None},
        {"case_number": 2, "revised_case": incomplete},
        *({"case_number": 722530 + i, "revised_case": incomplete} for i in range(16)),
    ]
    model = Mock()

    def structured(schema, method):
        count = schema["properties"]["reviews"]["maxItems"]
        assert schema["properties"]["reviews"]["minItems"] == count
        numbers = schema["$defs"]["CaseReview"]["properties"]["case_number"]["enum"]
        assert numbers == list(range(1, count + 1))
        return RunnableLambda(lambda _: {"reviews": rows if count == 2 else [rows[1]]})

    model.with_structured_output.side_effect = structured
    monkeypatch.setattr(reviewer, "chat_model", Mock(return_value=model))
    service = AdditionalCoverageService(repository, author, reviewer.TestCaseReviewer())
    result = await service.recommend(1)
    assert model.with_structured_output.call_count == 2
    assert result.unreviewed_cases == [2]
    assert result.proposals == draft


@pytest.mark.parametrize("numbers", [[3, 1], [2, 1, 2, 3], [3, 99, 1]])
async def test_retry_only_missing_or_ambiguous_case(saved_evaluation, numbers):
    repository = mock_repository()
    repository.get_evaluation.return_value = saved_evaluation
    author, critic = AsyncMock(), AsyncMock()
    draft = proposals()
    draft.cases.extend(
        draft.cases[0].model_copy(update={"title": title})
        for title in ("Bloquear conta", "Recuperar senha")
    )
    author.run_agent.return_value = draft
    critic.run_agent.side_effect = [
        ReviewReport(reviews=[
            dict(case_number=n, revised_case=draft.cases[0].model_copy(
                update={"title": f"Original {n}"}
            ))
            for n in numbers
        ]),
        ReviewReport(reviews=[
            dict(case_number=784195, revised_case=draft.cases[1].model_copy(
                update={"title": "Individual"}
            ))
        ]),
    ]
    result = await AdditionalCoverageService(repository, author, critic).recommend(1)
    author.run_agent.assert_awaited_once()
    assert critic.run_agent.await_count == 2
    assert critic.run_agent.await_args.args[0].proposals.cases == [draft.cases[1]]
    assert [case.title for case in result.proposals.cases] == [
        "Original 1", "Individual", "Original 3"
    ]


@pytest.mark.parametrize("field,value", [("test_step", 2), ("step_expected", " ")])
def test_reject_invalid_steps(field, value):
    data = proposals().model_dump()
    data["cases"][0]["steps"][0][field] = value
    with pytest.raises(ValidationError):
        CaseProposals.model_validate(data)


def test_proposal_endpoint(saved_evaluation):
    app = FastAPI()
    app.include_router(tickets.router)
    repository = mock_repository()
    author, critic = AsyncMock(), AsyncMock()
    service = AdditionalCoverageService(repository, author, critic)
    app.dependency_overrides[tickets._get_coverage_service] = lambda: service
    path = "/tickets/evaluations/1/test-case-proposals"
    with TestClient(app) as client:
        repository.get_evaluation.return_value = None
        assert client.post(path).status_code == 404
        repository.get_evaluation.return_value = saved_evaluation
        author.run_agent.return_value = proposals()
        critic.run_agent.return_value = ReviewReport(reviews=[])
        assert client.post(path).json()["unreviewed_cases"] == [1]
        critic.run_agent.return_value = ReviewReport(reviews=[
            dict(case_number=1, revised_case=None)
        ])
        response = client.post(path)
        assert response.status_code == 200
        assert response.json()["ticket_id"] == saved_evaluation.ticket_id
        assert response.json()["proposals"] == proposals().model_dump()
        assert "reviews" not in response.json()


async def test_saved_proposals_belong_to_one_evaluation():
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    author, critic = AsyncMock(), AsyncMock()
    author.run_agent.return_value = proposals()
    critic.run_agent.return_value = ReviewReport(reviews=[
        dict(case_number=1, revised_case=None)
    ])
    with Session(engine) as db:
        for number in (1, 2):
            db.add(TicketEvaluation(id=number, ticket_id="42", score=8, feedback="ok",
                                    verdict="ok", requested_checks=["test_cases"]))
        db.commit()
        repo = PostgreSQLEvaluationRepository(db)
        token = language.set("en-US")
        try:
            original = await AdditionalCoverageService(repo, author, critic).recommend(1)
        finally:
            language.reset(token)
        assert original.artifact.language == "en-US" and original.artifact.version
    with Session(engine) as db:
        repo = PostgreSQLEvaluationRepository(db)
        assert await AdditionalCoverageService(repo, author, critic).recommend(1) == original
        author.run_agent.assert_awaited_once()
        critic.run_agent.assert_awaited_once()
        versions = {item.id: item for item in repo.get_evaluations_by_ticket_id("42")}
        assert versions[1].case_proposals == original.model_dump()
        assert versions[2].case_proposals is None
        rows = WorkspaceReader(db, "org", "project").overview()["items"]
        assert {row["id"]: row["has_proposals"] for row in rows} == {1: True, 2: False}
        assert all(row["requested_checks"] == ["test_cases"] for row in rows)
