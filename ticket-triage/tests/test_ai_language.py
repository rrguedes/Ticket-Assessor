import json
from unittest.mock import MagicMock

import pytest
from langchain_core.runnables import RunnableLambda

from app.i18n import language
from app.schemas.scenario import ScenarioReferences
from app.schemas.ticket import QualityEvidence
from app.services.agent import scenario_splitter, ticket_evaluator_agent as evaluator
from app.services.agent.context_budget import ContextBudgetError
from app.services.agent.existing_defect_analyzer import ExistingDefectAnalyzer
from app.services.agent.output_language import _MESSAGES, localize_prompt
from app.services.agent.requirement_reviewer import _SYSTEM_PROMPT
from app.services.agent.ticket_summarizer_agent import TicketSummarizerAgent


@pytest.fixture
def english():
    token = language.set("en-US")
    try:
        yield
    finally:
        language.reset(token)


def test_default_language_and_message_parity():
    assert "em português" in localize_prompt(_SYSTEM_PROMPT)
    assert all(pt.strip() and en.strip() for pt, en in _MESSAGES.values())


def test_english_writing_rules_and_summary(english):
    prompt = localize_prompt(_SYSTEM_PROMPT)
    assert 'verbo "shall"' in prompt and "US English" in prompt
    assert "Acceptance criteria pending clarification" in TicketSummarizerAgent()._SYSTEM_PROMPT
    assert evaluator._quality_version() != evaluator.QUALITY_VERSION


@pytest.mark.asyncio
async def test_english_empty_defect_index(english):
    result = await ExistingDefectAnalyzer().analyze("Example", [])
    assert json.loads(result)["conclusion"].startswith("No similar defects")


@pytest.mark.asyncio
async def test_english_source_and_budget(english, monkeypatch):
    model = MagicMock()
    monkeypatch.setattr(scenario_splitter, "chat_model", lambda **kw: model)
    monkeypatch.setattr("app.services.agent.context_budget.text_counter", lambda _: len)
    model.num_ctx = 8192 + len(localize_prompt(scenario_splitter.PROMPT)) + 40

    def respond(prompt):
        assert "US English" in prompt.messages[0].content
        assert prompt.messages[1].content == "[1] Bloquear o comando."
        return ScenarioReferences(scenarios=[dict(behavior="Block the command", source_number=1)])

    model.with_structured_output.return_value = RunnableLambda(respond)
    splitter = scenario_splitter.ScenarioSplitter()
    result = await splitter.run_agent("Bloquear o comando.")
    assert result.scenarios[0].source == "Bloquear o comando."
    with pytest.raises(ContextBudgetError):
        await splitter.run_agent("x" * 55)


def test_english_evidence_validation(english):
    findings = {key: dict(status="present", evidence="text") for key in QualityEvidence.model_fields}
    findings.update(critical=False, evidence=dict(status="absent", evidence="No reproduction steps."))
    result = evaluator._parse_assessment(json.dumps(dict(
        feedback="No clear evidence.", findings=findings, strengths=[], additional_questions=[], verdict="OK",
    )))
    assert result.findings.evidence.evidence is None
    evaluator.validate_consistency(result)
    result.feedback = "Detailed reproduction steps."
    with pytest.raises(evaluator.InconsistentEvaluationError):
        evaluator.validate_consistency(result)
