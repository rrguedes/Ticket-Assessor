import asyncio
import json
from contextlib import nullcontext
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.messages import AIMessageChunk
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes import tickets
from app.database.connection import Base
from app.schemas.ticket import (
    AIEvaluationResult,
    EvaluateTicketRequest,
    EvaluationResponse,
)
from app.services.agent.ticket_evaluator_agent import TicketEvaluatorAgent
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.ticket_service import TicketTriageService


def assessment(result):
    return json.dumps(dict(
        feedback=result.feedback, verdict=result.verdict, strengths=[], additional_questions=[],
        findings={
            **{key: dict(status="present", evidence="x") for key in
               ("problem", "actual", "expected", "condition", "observable",
                "operation", "impact", "component")},
            "environment": dict(status="absent", evidence=None),
            "evidence": dict(status="absent", evidence=None),
            "critical": False,
        },
    ), ensure_ascii=False)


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
        evaluated_at=datetime.now(UTC),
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
        yield AIMessageChunk(content='{"feedback":"Avaliação')
        repo.save_evaluation.assert_not_called()
        if failure != "invalid_json":
            yield AIMessageChunk(content=' completa.",' + assessment(result).split(",", 1)[1])

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: Mock(astream=chunks))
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
        assert repo.save_evaluation.call_args.args[1].score == result.score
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

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: Mock(astream=chunks))
    response = await tickets.stream_ticket_evaluation(EvaluateTicketRequest(ticket_id="12345"))
    await asyncio.wait_for(response({"type": "http"}, receive, send), timeout=5)

    assert stream_closed.is_set()
    repo.save_evaluation.assert_not_called()


@pytest.mark.asyncio
async def test_existing_service_method_returns_saved_response(monkeypatch, stream_service):
    service, evaluator, repo, result, saved = stream_service

    async def chunks(_):
        yield AIMessageChunk(content=assessment(result))

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: Mock(astream=chunks))
    assert await service.evaluate_ticket("12345") == saved
    repo.save_evaluation.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("test_cases_found", [True, False])
async def test_history_restores_saved_evaluation_context(
    case_analyzer,
    monkeypatch, sample_ticket, test_cases_found
):
    evaluator = TicketEvaluatorAgent()
    result = AIEvaluationResult(score=8, feedback="Avaliação.", verdict="Pronto.")

    async def chunks(_):
        yield AIMessageChunk(content=assessment(result))

    monkeypatch.setattr(evaluator, "_generate_chain", lambda: Mock(astream=chunks))
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            service = TicketTriageService(
                ticket_fetcher=AsyncMock(fetch_ticket=AsyncMock(return_value=sample_ticket)),
                ai_evaluator=evaluator,
                summarizer=Mock(run_agent=Mock(return_value="Resumo")),
                evaluation_repo=PostgreSQLEvaluationRepository(session),
                test_case_analyzer=case_analyzer,
                requirements_retriever=Mock(search=Mock(return_value=[
                    Document(page_content="Requisito consultado.", metadata={"page": 2}),
                ])),
                test_case_retriever=Mock(search=Mock(return_value=[
                    {"case_id": 42, "content": "Caso consultado."},
                ] if test_cases_found else [])),
            )
            events = [
                event async for event in service.stream_evaluation(
                    sample_ticket.ticket_id, check_documents=True, check_test_cases=True
                )
            ]
        with Session(engine) as session:
            repo = PostgreSQLEvaluationRepository(session)
            history, total = repo.get_evaluations()
            assert total == 1
            assert repo.get_evaluations_by_ticket_id(sample_ticket.ticket_id) == history
            saved = history[0]
            assert saved.original_ticket == sample_ticket
            assert saved.quality_audit.summary == "Resumo"
            assert saved.model
            assert saved.duration_seconds >= 0
            assert saved.requested_checks == ["documents", "test_cases"]
            assert events[-1] == ("result", saved)
            assert saved.consulted_requirements[0].content == "Requisito consultado."
            if test_cases_found:
                assert saved.consulted_test_cases[0].case_id == 42
                assert saved.test_case_analysis.analysis[0].test_case_id == 42
                assert saved.test_case_analysis.overall_coverage == "Parcial"
                assert saved.test_case_coverage == saved.test_case_analysis.conclusion
            else:
                assert saved.consulted_test_cases == []
                assert "Nenhum caso relevante" in saved.test_case_coverage
    finally:
        engine.dispose()
