from unittest.mock import AsyncMock, Mock, call

import pytest
from langchain_core.messages import AIMessage
from ollama import ResponseError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.schemas.ticket import DefectExcerpt
from app.services.agent import ticket_summarizer_agent as module
from app.services.defect_summary_cache import summaries


@pytest.fixture
def defect():
    return DefectExcerpt(project="MRS", defect_id=17, title="Mapa", content="Falha", url="url")


def test_ticket_cache_is_reused_by_revision_and_content(tmp_path, sample_ticket, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'cache.db'}")
    summaries.create(engine)
    generate = Mock(side_effect=["Primeiro", "Segundo", "Terceiro"])
    monkeypatch.setattr(module.TicketSummarizerAgent, "_generate_ticket_summary", generate)
    sessions = sessionmaker(engine)
    ticket = sample_ticket.model_copy(update={"revision": 1})
    first = module.TicketSummarizerAgent(sessions).run_agent(ticket)
    agent = module.TicketSummarizerAgent(sessions)
    assert agent.run_agent(ticket) == first
    assert agent.run_agent(ticket.model_copy(update={"state": "Not Valid"})) == first
    tagged = ticket.model_copy(update={"title": "[MSA] " + ticket.title})
    assert agent.run_agent(tagged) == f"Título original: {tagged.title}\nPrimeiro"
    assert generate.call_count == 1
    assert agent.run_agent(ticket.model_copy(update={"revision": 2})).endswith("Segundo")
    assert agent.run_agent(ticket.model_copy(update={"description": "Novo"})).endswith("Terceiro")
    assert generate.call_count == 3
    engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("repeat_twice", [False, True])
async def test_repeat_retry_and_cache(monkeypatch, tmp_path, defect, repeat_twice):
    engine = create_engine(f"sqlite:///{tmp_path / 'cache.db'}")
    summaries.create(engine)
    error = ResponseError("prediction aborted, token repeat limit reached", -1)
    model = AsyncMock()
    model.ainvoke.side_effect = [error] * (2 if repeat_twice else 1) + [AIMessage(content="Resumo")]
    factory = Mock(return_value=model)
    monkeypatch.setattr(module, "_summary_model", factory)
    agent = module.TicketSummarizerAgent(sessionmaker(engine))
    result = await agent.run_agent_from_defect_excerpt(defect)
    assert factory.call_args_list == [call(), call(retry=True)]
    if repeat_twice:
        assert "indisponível" in result
    else:
        assert result == "Resumo"
    assert await agent.run_agent_from_defect_excerpt(defect) == "Resumo"
    assert model.ainvoke.await_count == (3 if repeat_twice else 2)
    engine.dispose()


@pytest.mark.asyncio
async def test_other_errors_propagate(monkeypatch, defect):
    model = AsyncMock()
    model.ainvoke.side_effect = ResponseError("model missing", 404)
    monkeypatch.setattr(module, "_summary_model", lambda: model)
    with pytest.raises(ResponseError, match="model missing"):
        await module.TicketSummarizerAgent().run_agent_from_defect_excerpt(defect)
    model.ainvoke.assert_awaited_once()
