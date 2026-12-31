"""Exercise the evaluator through its real prompt with a local model double."""

import json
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
    data = {key: dict(status="present", evidence="evidência") for key in QualityEvidence.model_fields}
    data["critical"] = False
    data.update({key: dict(status="absent", evidence=None) if value is None else value
                 for key, value in changes.items()})
    return QualityAssessment(feedback="ok", findings=data, strengths=[],
                             additional_questions=[], verdict="ok")


@pytest.mark.parametrize("kind,explicit,changes,score", [
    ("Bug", True, {}, 10),
    ("Bug", False, {}, 9),
    ("Bug", True, {"expected": None}, 6),
    ("Defect", True, {"evidence": None}, 6),
    ("User Story", True, {"impact": None, "critical": True}, 8),
    ("Defect", True, {"impact": dict(status="partial", evidence="Impacto sem escala")}, 9.5),
    ("Defect", True, {"condition": dict(status="partial", evidence="Ambíguo: condição inicial")}, 9.5),
    ("User Story", True, {"actual": None, "condition": None}, 8),
])
def test_score_limits(kind, explicit, changes, score):
    result = ticket_evaluator_agent.score_quality(assessment(**changes), "summary", kind, explicit)
    assert result.score == score
    assert result.quality_audit.prompt_version
    assert result.quality_audit.summary == "summary"


async def test_model_provides_evidence_only(monkeypatch):
    original = "Critérios de aceite:\n" + "\n".join(
        f"CA{i}: liberar acima de {i} unidades, exceto aos domingos." for i in range(40)
    )
    def respond(prompt):
        assert "ticket-123" in prompt.to_string()
        assert original in prompt.to_string()
        return AIMessage(content=assessment().model_dump_json())

    model = Mock(return_value=RunnableLambda(respond))
    monkeypatch.setattr(ticket_evaluator_agent, "chat_model", model)
    monkeypatch.setattr(ticket_evaluator_agent, "get_settings",
                        lambda: SimpleNamespace(use_local_models=True, local_model_name="local"))
    result = await TicketEvaluatorAgent().run_agent(
        "ticket-123", has_acceptance=True, original_fields=original
    )
    assert result.quality_audit.summary == "ticket-123"
    assert result.score == 10
    assert result.model
    assert model.call_args.kwargs["temperature"] == 0
    assert model.call_args.kwargs["ollama_options"]["seed"] == 42


def test_model_cannot_override_score():
    with pytest.raises(ValidationError):
        QualityAssessment.model_validate(dict(assessment().model_dump(), score=0))


@pytest.mark.parametrize("value", ["N/A", "Não informado", "Ambíguo: faltam dados", "Vago: tempo"])
def test_vague_evidence_cannot_receive_full_credit(value):
    with pytest.raises(ValidationError):
        assessment(condition={"status": "present", "evidence": value})


@pytest.mark.parametrize("feedback", [
    "Sem evidências claras.",
    "Faltam passos de reprodução detalhados.",
    "O ticket não apresenta evidências explícitas.",
    "As evidências não estão claras.",
    "Recomenda-se incluir evidências claras.",
    "Faltam evidências, mas o impacto está claro.",
    "Não há evidências",
])
def test_missing_evidence_is_not_a_positive_claim(feedback):
    value = assessment(evidence=None)
    value.feedback = feedback
    value.verdict = "Claro e objetivo."
    assert ticket_evaluator_agent.score_quality(value, "resumo", "Bug", True).score == 6


@pytest.mark.parametrize("feedback", [
    "O ticket contém evidências claras.",
    "Sem ambiente de teste, mas os passos de reprodução estão detalhados.",
])
def test_positive_evidence_still_conflicts_with_absence(feedback):
    value = assessment(evidence=None, environment=None)
    value.feedback = feedback
    with pytest.raises(ticket_evaluator_agent.InconsistentEvaluationError, match="evidence"):
        ticket_evaluator_agent.validate_consistency(value)


def empty_assessment():
    return assessment(**{k: None for k in QualityEvidence.model_fields if k != "critical"})


@pytest.mark.parametrize("recovery", [True, False])
async def test_inconsistent_feedback_retries_once(monkeypatch, recovery):
    agent = TicketEvaluatorAgent()
    invalid = empty_assessment()
    invalid.feedback = "O resumo descreve o problema e o impacto com clareza."
    responses = [invalid, assessment() if recovery else invalid]
    attempts = []

    async def chunks(inputs):
        attempts.append(inputs["retry"])
        yield AIMessage(content=responses.pop(0).model_dump_json())

    monkeypatch.setattr(agent, "_generate_chain", lambda: Mock(astream=chunks))
    if recovery:
        result = await agent.run_agent("Ticket do BOS", has_acceptance=True)
        assert result.score == 10
    else:
        with pytest.raises(ticket_evaluator_agent.InconsistentEvaluationError):
            await agent.run_agent("Ticket do BOS")
    assert len(attempts) == 2
    assert "Feedback" in attempts[1]


@pytest.mark.parametrize("key,text", [
    ("condition", "Não há critérios de aceitação explícitos no campo original."),
    ("observable", "Ausência de resultado observável."),
    ("evidence", " SEM   PASSOS DE REPRODUÇÃO "),
])
async def test_absence_explanation_needs_no_retry(monkeypatch, key, text):
    agent = TicketEvaluatorAgent()
    payload = assessment(**{key: None}).model_dump()
    payload["findings"][key]["evidence"] = text
    with pytest.raises(ValidationError):
        QualityAssessment.model_validate(payload)
    attempts = []

    async def chunks(inputs):
        attempts.append(inputs["retry"])
        yield AIMessage(content=json.dumps(payload))

    monkeypatch.setattr(agent, "_generate_chain", lambda: Mock(astream=chunks))
    result = await agent.run_agent("Ticket", has_acceptance=True)
    assert attempts == [""]
    assert result.score == 9
    assert getattr(result.quality_audit.findings, key).evidence is None


@pytest.mark.parametrize("text", [
    "Não há critérios de aceitação explícitos no campo original. O comando deve falhar.",
    "Sem evidências.",
    "A licença deve estar ativa.",
    "Não há critérios de aceite claros.",
])
async def test_ambiguous_absence_still_retries(monkeypatch, text):
    agent = TicketEvaluatorAgent()
    payload = assessment(condition=None).model_dump()
    payload["findings"]["condition"]["evidence"] = text
    attempts = []

    async def chunks(inputs):
        attempts.append(inputs["retry"])
        yield AIMessage(content=json.dumps(payload))

    monkeypatch.setattr(agent, "_generate_chain", lambda: Mock(astream=chunks))
    with pytest.raises(ticket_evaluator_agent.InconsistentEvaluationError):
        await agent.run_agent("Ticket")
    assert len(attempts) == 2


async def test_zero_needs_two_consistent_assessments(monkeypatch):
    agent = TicketEvaluatorAgent()
    calls = []

    async def chunks(inputs):
        calls.append(inputs["retry"])
        yield AIMessage(content=empty_assessment().model_dump_json())

    monkeypatch.setattr(agent, "_generate_chain", lambda: Mock(astream=chunks))
    assert (await agent.run_agent("Sem descrição.")).score == 0
    assert len(calls) == 2
    with pytest.raises(ticket_evaluator_agent.InconsistentEvaluationError):
        await agent.run_agent("1. Iniciar trem\n2. Forçar erro")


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
