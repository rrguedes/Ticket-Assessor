import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from app.api.routes import tickets
from app.schemas.glossary import Candidate
from app.schemas.requirement_design import RequirementContext
from app.schemas.ticket import DefectExcerpt, TestCaseExcerpt as Case
from app.services.agent import context_budget as budget
from app.services.agent import existing_defect_analyzer, existing_test_case_analyzer
from app.services.agent import glossary_agent, production_escape_analyzer
from app.services.agent import requirement_recommender as recommender
from app.services.agent import ticket_summarizer_agent


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setattr(budget, "text_counter", lambda _: len)
    return SimpleNamespace(num_ctx=8192 + 1000, num_predict=4096)


@pytest.mark.parametrize("key", ["sources", "evidence"])
@pytest.mark.parametrize("review", [True, False])
def test_budget_preserves_json_and_order(model, key, review):
    logs = "".join(f'12:00:01.{i} SYS "event" {i}\n' for i in range(100))
    context = {key: {"description": logs, "title": "Mapa", "acceptance_criteria": "Exibir mapa"},
               "vocabulary": "Glossário"}
    draft = "draft" if key == "sources" else "proposals"
    payload = {"context": context, draft: {"title": "Teste"}} if review else context
    original = deepcopy(payload)
    prefix = "Revise\n" if review else ""
    message = budget.fit_json(model, "Instruções", payload, key, prefix)
    assert payload == original
    assert len("Instruções") + len(message) <= 1000
    assert message.startswith(prefix)
    parsed = json.loads(message.removeprefix(prefix))
    fields = parsed.get("context", parsed)[key]
    assert "omitido" in fields["description"]
    fields["description"] = logs
    assert parsed == original


def test_serialization_and_review_instructions_count(model):
    payload = {"context": {"sources": {"description": '"' * 300}}, "draft": "a" * 200}
    message = budget.fit_json(model, "", payload, "sources")
    assert json.loads(message) == payload
    with pytest.raises(budget.ContextBudgetError):
        budget.fit_json(model, "b" * 200, payload, "sources")
    with pytest.raises(budget.ContextBudgetError):
        budget.fit_json(model, "", payload, "sources", "c" * 200)


def test_no_window_uses_reference_limit(model):
    model.num_ctx = None
    payload = {"evidence": {"description": "texto" * 1000}}
    assert json.loads(budget.fit_json(model, "prompt", payload, "evidence")) == payload
    assert budget.input_budget(model) == 24576
    with pytest.raises(budget.ContextBudgetError):
        budget.fit_json(model, "", {"evidence": {"description": "X" * 25000}}, "evidence")


async def test_retry_and_generation_reserve_count(model):
    prompt = ChatPromptTemplate.from_messages([("system", "QA"), ("human", "{ticket}{retry}")])
    inputs = dict(ticket="a" * 990, retry="")
    assert await budget.fit_inputs(model, prompt, inputs, "ticket") == inputs
    with pytest.raises(budget.ContextBudgetError):
        await budget.fit_inputs(model, prompt, dict(inputs, retry="Avalie novamente"), "ticket")
    model.num_predict += 10
    with pytest.raises(budget.ContextBudgetError):
        await budget.fit_inputs(model, prompt, inputs, "ticket")


@pytest.fixture
def limited_chat(monkeypatch, model):
    invoke = MagicMock()
    model.with_structured_output = Mock(return_value=RunnableLambda(lambda prompt: invoke(prompt)))
    for module in (production_escape_analyzer, existing_defect_analyzer,
                   existing_test_case_analyzer, glossary_agent):
        monkeypatch.setattr(module, "chat_model", lambda **kwargs: model)
    return invoke


async def test_production_uses_tokens_and_preserves_negation(monkeypatch, limited_chat):
    monkeypatch.setattr(budget, "text_counter", lambda _: lambda text: len(text.split()))
    limited_chat.return_value = SimpleNamespace(
        signal="negative", source_number=1,
        model_dump=lambda **kwargs: dict(signal="negative", confidence="high", reason="Negação"),
    )
    agent = production_escape_analyzer.ProductionEscapeAnalyzer()
    text = "Não ocorre em produção.\n" + "á" * 12000
    result = await agent.run_agent(text)
    assert result.signal == "negative" and result.quote == "Não ocorre em produção."
    limited_chat.assert_called_once()
    assert (await agent.run_agent("produção " * 2000)).signal == "uncertain"
    limited_chat.assert_called_once()


async def test_oversized_comparisons_do_not_drop_ids(model, limited_chat):
    model.num_ctx = 15000
    cases = [Case(case_id=i, title="Teste", products=[], url="", content="X" * 8000)
             for i in (1, 2)]
    result = await existing_test_case_analyzer.ExistingTestCaseAnalyzer().analyze("ticket", cases)
    assert result.overall_coverage == "Inconclusiva" and not result.analysis
    defects = [dict(project="Example", defect_id=i, summary="X" * 8000) for i in (1, 2)]
    assert await existing_defect_analyzer.ExistingDefectAnalyzer().analyze("ticket", defects) is None
    limited_chat.assert_not_called()


async def test_glossary_preserves_sources_on_overflow(limited_chat):
    text = "ABC " * 500
    candidate = Candidate(term="ABC", evidence=[dict(source="doc", excerpt=text)],
                          counts={}, fingerprint="1")
    with pytest.raises(budget.ContextBudgetError):
        await glossary_agent.TermDiscoveryAgent().run_agent(text)
    with pytest.raises(budget.ContextBudgetError):
        await glossary_agent.GlossaryAgent().run_agent(candidate)
    limited_chat.assert_not_called()


async def test_defect_summary_overflow_is_retryable(monkeypatch, model):
    model.ainvoke = AsyncMock()
    monkeypatch.setattr(ticket_summarizer_agent, "_summary_model", lambda: model)
    agent = ticket_summarizer_agent.TicketSummarizerAgent()
    defect = DefectExcerpt(project="Example", defect_id=17, title="Mapa", content="X" * 5000, url="")
    result = await agent.run_agent_from_defect_excerpt(defect)
    assert agent.defect_degraded and "contexto" in result
    model.ainvoke.assert_not_awaited()


async def test_excessive_narrative_skips_inference(model, monkeypatch):
    invoke = Mock()
    model.with_structured_output = Mock(return_value=RunnableLambda(invoke))
    monkeypatch.setattr(recommender, "chat_model", lambda **kwargs: model)
    value = RequirementContext(sources={"description": "narrativa " * 200})
    with pytest.raises(budget.ContextBudgetError):
        await recommender.RequirementRecommender().run_agent(value)
    invoke.assert_not_called()


@pytest.mark.parametrize("route,dependency", [
    ("requirement-proposals", tickets._get_requirement_service),
    ("test-case-proposals", tickets._get_coverage_service),
])
def test_budget_error_reaches_proposal_client(route, dependency):
    app = FastAPI()
    app.include_router(tickets.router)
    service = AsyncMock()
    service.recommend.side_effect = budget.ContextBudgetError("Contexto insuficiente.")
    app.dependency_overrides[dependency] = lambda: service
    with TestClient(app) as client:
        response = client.post(f"/tickets/evaluations/1/{route}")
    assert response.status_code == 422
    assert response.json()["detail"] == "Contexto insuficiente."
