from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.api.routes import tickets
from app.schemas.test_design import CaseProposals, ReviewReport
from app.services.additional_coverage import AdditionalCoverageService
from app.services.agent import test_case_recommender as generator
from app.services.agent import test_case_reviewer as reviewer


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


async def test_agents_share_evidence_and_proposal(saved_evaluation, monkeypatch):
    repository = Mock()
    repository.get_evaluation.return_value = saved_evaluation
    inputs = []

    def respond(prompt):
        inputs.append(prompt.messages[1].content)
        if len(inputs) == 1:
            return proposals()
        return ReviewReport(reviews=[dict(
            case_number=1, assessment="Falta precisão",
            improvements=["Passo 1: especificar a evidência da recusa."],
        )])

    model = Mock()
    model.with_structured_output.return_value = RunnableLambda(respond)
    for module in (generator, reviewer):
        monkeypatch.setattr(module, "chat_model", Mock(return_value=model))
    service = AdditionalCoverageService(
        repository, generator.TestCaseRecommender(), reviewer.TestCaseReviewer()
    )
    result = await service.recommend(saved_evaluation.id)
    assert len(inputs) == 2
    assert all(saved_evaluation.ticket_title in text for text in inputs)
    assert "Recusar senha inválida" in inputs[1]
    assert '"case_number": 1' in inputs[1]
    assert result.proposals == proposals()
    assert result.reviews[0].improvements


async def test_skip_unnecessary_calls(saved_evaluation):
    repository = Mock()
    author, critic = AsyncMock(), AsyncMock()
    service = AdditionalCoverageService(repository, author, critic)
    repository.get_evaluation.return_value = None
    assert await service.recommend(1) is None
    author.run_agent.assert_not_awaited()
    repository.get_evaluation.return_value = saved_evaluation
    author.run_agent.return_value = CaseProposals(
        cases=[], clarification_questions=["Qual a regra?"], rationale="Faltam dados"
    )
    assert (await service.recommend(1)).reviews == []
    critic.run_agent.assert_not_awaited()


@pytest.mark.parametrize("numbers", [[], [2], [1, 1]])
async def test_reject_mismatched_reviews(saved_evaluation, numbers):
    repository = Mock()
    repository.get_evaluation.return_value = saved_evaluation
    author, critic = AsyncMock(), AsyncMock()
    author.run_agent.return_value = proposals()
    critic.run_agent.return_value = ReviewReport(reviews=[
        dict(case_number=n, assessment="Adequado", improvements=[]) for n in numbers
    ])
    with pytest.raises(ValueError, match="cada proposta"):
        await AdditionalCoverageService(repository, author, critic).recommend(1)
    assert critic.run_agent.await_count == 2


@pytest.mark.parametrize("numbers", [[3, 1], [2, 1, 2, 3], [3, 99, 1]])
async def test_retry_only_missing_or_ambiguous_case(saved_evaluation, numbers):
    repository = Mock()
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
            dict(case_number=n, assessment=f"Original {n}", improvements=[])
            for n in numbers
        ]),
        ReviewReport(reviews=[
            dict(case_number=1, assessment="Individual", improvements=[])
        ]),
    ]
    result = await AdditionalCoverageService(repository, author, critic).recommend(1)
    author.run_agent.assert_awaited_once()
    assert critic.run_agent.await_count == 2
    assert critic.run_agent.await_args.args[0].proposals.cases == [draft.cases[1]]
    assert [(r.case_number, r.assessment) for r in result.reviews] == [
        (1, "Original 1"), (2, "Individual"), (3, "Original 3")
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
    repository = Mock()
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
        assert client.post(path).status_code == 502
        critic.run_agent.return_value = ReviewReport(reviews=[
            dict(case_number=1, assessment="Adequado", improvements=[])
        ])
        response = client.post(path)
        assert response.status_code == 200
        assert response.json()["ticket_id"] == saved_evaluation.ticket_id
        assert response.json()["reviews"][0]["case_number"] == 1
