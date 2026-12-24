"""Exercise the evaluator through its real prompt with a local model double."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.schemas.ticket import QualityAssessment, QualityEvidence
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


def assessment(**changes):
    data = {key: "evidência" for key in QualityEvidence.model_fields}
    data["critical"] = False
    data.update(changes)
    return QualityAssessment(feedback="ok", findings=data, strengths=[],
                             additional_questions=[], verdict="ok")


@pytest.mark.parametrize("kind,explicit,changes,score", [
    ("Bug", True, {}, 10),
    ("Bug", False, {}, 9),
    ("Bug", True, {"expected": None}, 6),
    ("Defect", True, {"evidence": None}, 6),
    ("User Story", True, {"impact": None, "critical": True}, 8),
    ("Defect", True, {"impact": "N/A – não documentado", "critical": True}, 8),
    ("Defect", True, {"evidence": "Não informado"}, 6),
    ("User Story", True, {"actual": None, "condition": None}, 8),
])
def test_score_limits(kind, explicit, changes, score):
    result = ticket_evaluator_agent.score_quality(assessment(**changes), "summary", kind, explicit)
    assert result.score == score
    assert result.quality_audit.prompt_version
    assert result.quality_audit.summary == "summary"


async def test_model_provides_evidence_only(monkeypatch):
    def respond(prompt):
        assert "ticket-123" in prompt.to_string()
        return AIMessage(content=assessment().model_dump_json())

    model = Mock(return_value=RunnableLambda(respond))
    monkeypatch.setattr(ticket_evaluator_agent, "chat_model", model)
    monkeypatch.setattr(ticket_evaluator_agent, "get_settings",
                        lambda: SimpleNamespace(use_local_models=True, local_model_name="local"))
    result = await TicketEvaluatorAgent().run_agent("ticket-123", has_acceptance=True)
    assert result.score == 10
    assert result.model
    assert model.call_args.kwargs["temperature"] == 0
    assert model.call_args.kwargs["ollama_options"]["seed"] == 42


def test_model_cannot_override_score():
    with pytest.raises(ValidationError):
        QualityAssessment.model_validate(dict(assessment().model_dump(), score=0))


async def test_cloud_evaluation_uses_same_schema(monkeypatch):
    model = Mock()
    model.bind.return_value = RunnableLambda(
        lambda _: AIMessage(content=assessment().model_dump_json())
    )
    monkeypatch.setattr(ticket_evaluator_agent, "chat_model", Mock(return_value=model))
    monkeypatch.setattr(ticket_evaluator_agent, "get_settings",
                        lambda: SimpleNamespace(use_local_models=False, openai_model="cloud"))
    result = await TicketEvaluatorAgent().run_agent("Resumo", has_acceptance=True)
    assert result.score == 10
    assert result.model == "cloud"
    schema = model.bind.call_args.kwargs["response_format"]["json_schema"]
    assert schema["schema"] == QualityAssessment.model_json_schema()
