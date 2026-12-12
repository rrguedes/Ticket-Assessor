import asyncio
import json
from contextlib import nullcontext
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessageChunk

from app.api.routes import tickets
from app.schemas.ticket import AIEvaluationResult, EvaluateTicketRequest, EvaluationResponse
from app.services.agent.ticket_evaluator_agent import TicketEvaluatorAgent
from app.services.ticket_service import TicketTriageService


@pytest.fixture
def stream_service(monkeypatch, sample_ticket):
    evaluator = TicketEvaluatorAgent()
    result = AIEvaluationResult(score=8, feedback="Avaliação completa.", verdict="Pronto.")
    saved = EvaluationResponse(
        **result.model_dump(),
        id=1,
        ticket_id=sample_ticket.ticket_id,
        ticket_title=sample_ticket.title,
        ticket_type=sample_ticket.ticket_type,
        ticket_state=sample_ticket.state,
        evaluated_at=datetime.now(timezone.utc),
    )
    repo = Mock()
    repo.save_evaluation.return_value = saved
    service = TicketTriageService(
        ticket_fetcher=AsyncMock(fetch_ticket=AsyncMock(return_value=sample_ticket)),
        ai_evaluator=evaluator,
        summarizer=Mock(run_agent=Mock(return_value="Resumo do ticket")),
        evaluation_repo=repo,
    )
    monkeypatch.setattr(tickets, "SessionLocal", nullcontext)
    monkeypatch.setattr(tickets, "_get_service", lambda db: service)
    return service, evaluator, repo, result, saved


@pytest.mark.parametrize("failure", [None, "invalid_json", "save"])
def test_stream_endpoint(monkeypatch, stream_service, failure):
    _, evaluator, repo, result, saved = stream_service

    async def chunks(inputs):
        assert inputs["ticket"] == "Resumo do ticket"
        yield AIMessageChunk(content='{"score":8,"feedback":"Avaliação')
        repo.save_evaluation.assert_not_called()
        if failure != "invalid_json":
            yield AIMessageChunk(content=' completa.","verdict":"Pronto."}')

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: (Mock(astream=chunks), ""))
    if failure == "save":
        repo.save_evaluation.side_effect = RuntimeError("database unavailable")
    app = FastAPI()
    app.include_router(tickets.router, prefix="/triage")
    response = TestClient(app).post("/triage/tickets/evaluate/stream", json={"ticket_id": "12345"})
    events = [json.loads(line) for line in response.iter_lines()]

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert events[0]["type"] == "status"
    assert {"type": "preview", "data": "Avaliação"} in events
    if failure:
        assert events[-1]["type"] == "error"
        assert all(event["type"] != "result" for event in events)
        assert repo.save_evaluation.call_count == (1 if failure == "save" else 0)
    else:
        assert events[-1] == {"type": "result", "data": saved.model_dump(mode="json")}
        assert repo.save_evaluation.call_args.args[1] == result
        repo.save_evaluation.assert_called_once()


@pytest.mark.asyncio
async def test_disconnect_closes_model_stream_before_persistence(monkeypatch, stream_service):
    _, evaluator, repo, _, _ = stream_service
    preview_sent = asyncio.Event()
    stream_closed = asyncio.Event()

    async def chunks(_):
        try:
            yield AIMessageChunk(content='{"feedback":"Prévia')
            await asyncio.Event().wait()
        finally:
            stream_closed.set()

    async def receive():
        await preview_sent.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if message.get("more_body") and json.loads(message["body"])["type"] == "preview":
            preview_sent.set()

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: (Mock(astream=chunks), ""))
    response = await tickets.stream_ticket_evaluation(EvaluateTicketRequest(ticket_id="12345"))
    await asyncio.wait_for(response({"type": "http"}, receive, send), timeout=5)

    assert stream_closed.is_set()
    repo.save_evaluation.assert_not_called()


@pytest.mark.asyncio
async def test_existing_service_method_returns_saved_response(monkeypatch, stream_service):
    service, evaluator, repo, result, saved = stream_service

    async def chunks(_):
        yield AIMessageChunk(content=result.model_dump_json())

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: (Mock(astream=chunks), ""))
    assert await service.evaluate_ticket("12345") == saved
    repo.save_evaluation.assert_called_once()
