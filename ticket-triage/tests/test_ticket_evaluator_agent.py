"""Exercise the evaluator through its real prompt with a local model double."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.services.agent import chat, ticket_evaluator_agent
from app.services.agent.ticket_evaluator_agent import TicketEvaluatorAgent
from app.services.agent.ticket_summarizer_agent import TicketSummarizerAgent
from app.services.interfaces import AgentInterface


def test_agent_contract():
    assert isinstance(TicketEvaluatorAgent(), AgentInterface)
    assert isinstance(TicketSummarizerAgent(), AgentInterface)
    with pytest.raises(TypeError):
        AgentInterface()


@pytest.mark.parametrize("local", [True, False])
def test_model_selection(monkeypatch, local):
    settings = SimpleNamespace(
        use_local_models=local,
        local_models_base_url="http://localhost:11434",
        local_model_name="local-model",
        openai_model="cloud-model",
        openai_api_key="test",
    )
    monkeypatch.setattr(chat, "get_settings", lambda: settings)
    provider = Mock()
    monkeypatch.setattr(chat, "ChatOllama" if local else "ChatOpenAI", provider)
    assert chat.chat_model() is provider.return_value
    assert provider.call_args.kwargs["model"] == ("local-model" if local else "cloud-model")


@pytest.fixture
def model(monkeypatch):
    prompts = []
    responses = []

    def respond(prompt):
        prompts.append(prompt.to_string())
        return AIMessage(content=json.dumps(responses.pop(0)))

    monkeypatch.setattr(ticket_evaluator_agent, "chat_model", lambda: RunnableLambda(respond))
    return prompts, responses


@pytest.mark.asyncio
@pytest.mark.parametrize("questions", [[], ["Which version?"]])
async def test_evaluation_with_context(model, questions):
    prompts, responses = model
    responses.append(dict(score=3 if questions else 9, feedback="detail", verdict="ok",
                          additional_questions=questions, test_case_coverage="partial"))
    result = await TicketEvaluatorAgent().run_agent("ticket-123", "req-4", "case-7", "defect-88")
    assert all(value in prompts[0] for value in ("ticket-123", "req-4", "case-7", "defect-88"))
    assert result.score == (3 if questions else 9)
    assert result.feedback == "detail"
    assert result.additional_questions == questions
    assert result.strengths == []
    assert result.test_case_coverage == "partial"


@pytest.mark.asyncio
async def test_missing_verdict_is_rejected(model):
    _, responses = model
    responses.append(dict(score=5, feedback="detail"))
    with pytest.raises(ValidationError, match="verdict"):
        await TicketEvaluatorAgent().run_agent("ticket-123")


@pytest.mark.asyncio
@pytest.mark.parametrize("scores", [[5, 6, 6], [5, 6, 7, 8]])
async def test_refinement_stops_at_stability_or_limit(monkeypatch, model, scores):
    prompts, responses = model
    monkeypatch.setattr(ticket_evaluator_agent, "_MAX_EVALUATION_ITERATIONS", 4)
    responses.extend(dict(score=score, feedback="detail", verdict="ok") for score in scores)
    result = await TicketEvaluatorAgent().run_agent("ticket-123")
    assert len(prompts) == len(scores)
    assert result.score == scores[-1]
    assert "detail" in prompts[1]
