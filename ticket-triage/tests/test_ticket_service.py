"""
Unit tests for TicketTriageService.
All dependencies are replaced with mocks — no real network or DB calls.
"""

from datetime import UTC, datetime
from unittest.mock import ANY, AsyncMock, MagicMock

import pytest
from langchain_core.documents import Document

from app.schemas.ticket import AIEvaluationResult, EvaluationResponse, TicketData
from app.services.ticket_service import TicketTriageService

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def mock_fetcher():
    return AsyncMock()


@pytest.fixture
def mock_evaluator():
    return AsyncMock()


@pytest.fixture
def mock_repo():
    return MagicMock()


@pytest.fixture
def service(mock_fetcher, mock_evaluator, mock_repo) -> TicketTriageService:
    return TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=mock_evaluator,
        summarizer=MagicMock(run_agent=MagicMock(return_value="Resumo")),
        evaluation_repo=mock_repo,
    )


# ── evaluate_ticket ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_evaluate_ticket_calls_all_dependencies(
    service,
    mock_fetcher,
    mock_evaluator,
    mock_repo,
    sample_ticket,
    good_evaluation,
    saved_evaluation,
):
    sample_ticket = sample_ticket.model_copy(update={
        "title": "[MSA] Falha",
        "repro_steps": "1. Abrir\n2. Confirmar",
        "root_cause_description": "Timeout de 30 segundos",
        "acceptance_criteria": "CA01: Deve funcionar melhor.\nCA02: Bloquear se saldo < 5.",
    })
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = good_evaluation
    mock_repo.save_evaluation.return_value = saved_evaluation

    result = await service.evaluate_ticket("12345")

    mock_fetcher.fetch_ticket.assert_awaited_once_with("12345")
    mock_evaluator.run_agent.assert_awaited_once_with(
        "Resumo", ticket_type="User Story", has_acceptance=True, original_fields=ANY
    )
    originals = mock_evaluator.run_agent.await_args.kwargs["original_fields"]
    assert sample_ticket.acceptance_criteria in originals
    assert sample_ticket.title in originals
    assert sample_ticket.repro_steps in originals
    assert sample_ticket.root_cause_description in originals
    mock_repo.save_evaluation.assert_called_once_with(
        sample_ticket, good_evaluation, consulted_requirements=[], consulted_test_cases=[],
        duration_seconds=ANY, requested_checks=[], test_case_analysis=None,
    )
    assert result == saved_evaluation


@pytest.mark.asyncio
async def test_evaluate_ticket_returns_saved_evaluation(
    service,
    mock_fetcher,
    mock_evaluator,
    mock_repo,
    sample_ticket,
    good_evaluation,
    saved_evaluation,
):
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = good_evaluation
    mock_repo.save_evaluation.return_value = saved_evaluation

    result = await service.evaluate_ticket("12345")

    assert result.id == 1
    assert result.score == 8.5
    assert result.ticket_id == "12345"


@pytest.mark.asyncio
async def test_evaluate_ticket_uses_requirements_when_requested(
    mock_fetcher,
    mock_evaluator,
    mock_repo,
    sample_ticket,
    good_evaluation,
    saved_evaluation,
):
    requirements_retriever = MagicMock()
    requirements_retriever.search.return_value = [
        Document(
            page_content="O modo CBL exige confirmação do estado antes da transição.",
            metadata={"collection": "Modos_Operacao_CBL", "page": 12},
        )
    ]
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = good_evaluation
    mock_repo.save_evaluation.return_value = saved_evaluation
    service = TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=mock_evaluator,
        summarizer=MagicMock(run_agent=MagicMock(return_value="Resumo")),
        evaluation_repo=mock_repo,
        requirements_retriever=requirements_retriever,
    )

    await service.evaluate_ticket("12345", check_documents=True)

    requirements_retriever.search.assert_called_once()
    query = requirements_retriever.search.call_args.args[0]
    assert sample_ticket.title in query
    assert "requirements_context" not in mock_evaluator.run_agent.call_args.kwargs
    document = mock_repo.save_evaluation.call_args.kwargs["consulted_requirements"][0]
    assert document.collection == "Modos_Operacao_CBL"
    assert document.page == 12


@pytest.mark.asyncio
async def test_evaluate_ticket_uses_test_case_rag_and_returns_matches(
    case_analyzer,
    mock_fetcher,
    mock_evaluator,
    mock_repo,
    sample_ticket,
):
    test_case_retriever = MagicMock()
    test_case_retriever.search.return_value = [
        {
            "case_id": 42,
            "title": "Verificar parada do trem",
            "products": "TWC,CBL",
            "url": "https://example.org/case/42",
            "content": "Pré-condições: trem parado\nPasso 1: Enviar comando",
            "distance": 0.18,
        }
    ]
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = AIEvaluationResult(
        score=8,
        feedback="Ticket adequado.",
        verdict="Pode ser testado.",
        test_case_coverage="Resultado conflitante do avaliador geral.",
    )
    mock_repo.save_evaluation.return_value = EvaluationResponse(
        id=1,
        ticket_id="12345",
        ticket_title=sample_ticket.title,
        ticket_type=sample_ticket.ticket_type,
        ticket_state=sample_ticket.state,
        score=8,
        feedback="Ticket adequado.",
        strengths=[],
        additional_questions=[],
        evaluated_at=datetime.now(UTC),
        verdict="Pode ser testado.",
    )
    service = TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=mock_evaluator,
        summarizer=MagicMock(run_agent=MagicMock(return_value="Resumo")),
        evaluation_repo=mock_repo,
        test_case_retriever=test_case_retriever,
        test_case_analyzer=case_analyzer,
    )

    await service.evaluate_ticket("12345", check_test_cases=True)
    saved = mock_repo.save_evaluation.call_args

    test_case_retriever.search.assert_called_once()
    assert "test_cases_context" not in mock_evaluator.run_agent.call_args.kwargs
    case_analyzer.analyze.assert_awaited_once()
    assert case_analyzer.analyze.await_args.args[1][0].title == "Verificar parada do trem"
    assert saved.kwargs["test_case_analysis"].analysis[0].test_case_id == 42
    assert saved.args[1].test_case_coverage.startswith("Cobertura parcial")
    assert saved.kwargs["consulted_test_cases"][0].case_id == 42
    assert saved.kwargs["consulted_test_cases"][0].products == ["TWC", "CBL"]


@pytest.mark.asyncio
async def test_evaluate_ticket_reports_when_test_case_search_has_no_matches(
    case_analyzer,
    mock_fetcher,
    mock_evaluator,
    mock_repo,
    sample_ticket,
):
    test_case_retriever = MagicMock()
    test_case_retriever.search.return_value = []
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = AIEvaluationResult(
        score=6,
        feedback="Ticket incompleto.",
        verdict="Precisa de esclarecimentos.",
    )
    mock_repo.save_evaluation.return_value = EvaluationResponse(
        id=1,
        ticket_id="12345",
        ticket_title=sample_ticket.title,
        ticket_type=sample_ticket.ticket_type,
        ticket_state=sample_ticket.state,
        score=6,
        feedback="Ticket incompleto.",
        strengths=[],
        additional_questions=[],
        evaluated_at=datetime.now(UTC),
        verdict="Precisa de esclarecimentos.",
    )
    service = TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=mock_evaluator,
        summarizer=MagicMock(run_agent=MagicMock(return_value="Resumo")),
        evaluation_repo=mock_repo,
        test_case_retriever=test_case_retriever,
        test_case_analyzer=case_analyzer,
    )

    await service.evaluate_ticket("12345", check_test_cases=True)
    saved = mock_repo.save_evaluation.call_args

    assert "não há evidência suficiente" in saved.args[1].test_case_coverage
    assert saved.kwargs["consulted_test_cases"] == []


@pytest.mark.asyncio
async def test_evaluate_ticket_analyzes_and_persists_existing_defects(
    mock_fetcher,
    mock_repo,
    sample_ticket,
):
    evaluator = AsyncMock()
    evaluator.run_agent.return_value = AIEvaluationResult(
        score=8,
        feedback="Ticket adequado.",
        verdict="Pode ser testado.",
    )
    summarizer = MagicMock()
    summarizer.run_agent_from_defect_excerpt = AsyncMock(return_value="Resumo 88")
    summarizer.run_agent.return_value = "Resumo do ticket atual."
    defect_retriever = MagicMock()
    defect_retriever.search.return_value = [
        {
            "defect_id": 88,
            "project": "MRS",
            "title": "Mapa não carrega no CAD",
            "ticket_type": "Bug",
            "state": "Closed",
            "priority": "High",
            "ticket_data": TicketData(
                ticket_id="88",
                title="Mapa não carrega no CAD",
                description="O mapa fica em branco.",
                ticket_type="Bug",
                state="Closed",
                priority="High",
                comments=["Falha reproduzida."],
            ).model_dump_json(),
            "created_at": "2024-06-02T10:00:00Z",
            "url": "https://dev.azure.com/example/MRS/_workitems/edit/88",
            "content": "Description: O mapa fica em branco.",
            "distance": 0.12,
        }
    ]
    defect_analyzer = AsyncMock()
    defect_analyzer.analyze.return_value = (
        "Possivelmente relacionado; confirmar a versão."
    )
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_repo.save_evaluation.return_value = EvaluationResponse(
        id=1,
        ticket_id=sample_ticket.ticket_id,
        ticket_title=sample_ticket.title,
        ticket_type=sample_ticket.ticket_type,
        ticket_state=sample_ticket.state,
        score=8,
        feedback="Ticket adequado.",
        strengths=[],
        additional_questions=[],
        evaluated_at=datetime.now(UTC),
        verdict="Pode ser testado.",
    )
    service = TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=evaluator,
        summarizer=summarizer,
        evaluation_repo=mock_repo,
        defect_retriever=defect_retriever,
        defect_analyzer=defect_analyzer,
    )

    await service.evaluate_ticket("12345", check_existing_defects=True)

    query = defect_retriever.search.call_args.args[0]
    assert query == "Resumo do ticket atual."
    summarizer.run_agent.assert_called_once_with(sample_ticket)
    summarizer.run_agent_from_defect_excerpt.assert_awaited_once()
    defect_analyzer.analyze.assert_awaited_once()
    analyzed_defects = defect_analyzer.analyze.call_args.args[1]
    assert analyzed_defects[0]["project"] == "MRS"
    assert analyzed_defects[0]["defect_id"] == 88
    content = defect_retriever.search.return_value[0]["content"]
    assert "content" not in analyzed_defects[0]
    assert analyzed_defects[0]["summary"] == "Resumo 88"
    assert "existing_defects_context" not in evaluator.run_agent.call_args.kwargs
    saved_kwargs = mock_repo.save_evaluation.call_args.kwargs
    assert saved_kwargs["existing_defect_analysis"].startswith("Possivelmente")
    assert saved_kwargs["consulted_defects"][0].defect_id == 88
    assert saved_kwargs["consulted_defects"][0].content == content


@pytest.mark.asyncio
@pytest.mark.parametrize(("matches", "expected"), [
    ([12345, 88, 89, 90], [88, 89, 90]),
    ([88, "12345", 89], [88, 89]),
    ([88, 89, 90, 91], [88, 89, 90]),
    ([12345], []),
])
async def test_only_other_defects_are_summarized_analyzed_and_saved(
    mock_fetcher, mock_evaluator, mock_repo, sample_ticket, good_evaluation,
    saved_evaluation, matches, expected,
):
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = good_evaluation
    mock_repo.save_evaluation.return_value = saved_evaluation
    retriever = MagicMock()
    retriever.search.return_value = [
        dict(defect_id=i, project="MRS", url="https://example.org", content=str(i))
        for i in matches
    ]
    summarizer = MagicMock()
    summarizer.run_agent.return_value = "Ticket"
    summarizer.run_agent_from_defect_excerpt = AsyncMock(return_value="Resumo")
    analyzer = AsyncMock()
    analyzer.analyze.return_value = "Análise"
    service = TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=mock_evaluator,
        evaluation_repo=mock_repo,
        summarizer=summarizer,
        defect_retriever=retriever,
        defect_analyzer=analyzer,
    )
    await service.evaluate_ticket("12345", check_existing_defects=True)

    retriever.search.assert_called_once_with("Ticket", k=4)
    calls = summarizer.run_agent_from_defect_excerpt.await_args_list
    assert [call.args[0].defect_id for call in calls] == expected
    assert [d["defect_id"] for d in analyzer.analyze.await_args.args[1]] == expected
    assert "existing_defects_context" not in mock_evaluator.run_agent.await_args.kwargs
    saved = mock_repo.save_evaluation.call_args.kwargs["consulted_defects"]
    assert [d.defect_id for d in saved] == expected


@pytest.mark.asyncio
async def test_invalid_defects_preserve_evaluation_and_mark_retry(
    mock_fetcher, mock_evaluator, mock_repo, sample_ticket, good_evaluation, saved_evaluation,
):
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.return_value = good_evaluation
    mock_repo.save_evaluation.return_value = saved_evaluation
    service = TicketTriageService(
        mock_fetcher, mock_evaluator,
        MagicMock(run_agent=MagicMock(return_value="Ticket"),
                  run_agent_from_defect_excerpt=AsyncMock(return_value="Resumo")),
        mock_repo,
        defect_retriever=MagicMock(search=MagicMock(return_value=[
            dict(defect_id=88, project="MRS", url="https://example.org", content="Falha")
        ])),
        defect_analyzer=AsyncMock(analyze=AsyncMock(return_value=None)),
        planner=MagicMock(prepare=MagicMock(return_value=({"reused": [], "retryable": []}, None))),
    )
    await service.evaluate_ticket("12345", check_existing_defects=True)
    saved = mock_repo.save_evaluation.call_args.kwargs
    assert saved["analysis_metadata"]["retryable"] == ["existing_defects"]
    assert saved["consulted_defects"][0].defect_id == 88
    assert "Reprocesse" in saved["existing_defect_analysis"]


def test_defect_search_result_requires_content():
    with pytest.raises(KeyError, match="content"):
        TicketTriageService._serialize_defects(
            [{"project": "MRS", "defect_id": 88, "url": "https://example.org/88"}]
        )


@pytest.mark.asyncio
async def test_evaluate_ticket_propagates_fetcher_exception(
    service,
    mock_fetcher,
    mock_evaluator,
    mock_repo,
):
    mock_fetcher.fetch_ticket.side_effect = ValueError("Ticket not found")

    with pytest.raises(ValueError, match="Ticket not found"):
        await service.evaluate_ticket("00000")

    mock_evaluator.run_agent.assert_not_awaited()
    mock_repo.save_evaluation.assert_not_called()


@pytest.mark.asyncio
async def test_evaluate_ticket_propagates_ai_exception(
    service,
    mock_fetcher,
    mock_evaluator,
    mock_repo,
    sample_ticket,
):
    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_evaluator.run_agent.side_effect = RuntimeError("OpenAI error")

    with pytest.raises(RuntimeError, match="OpenAI error"):
        await service.evaluate_ticket("12345")

    mock_repo.save_evaluation.assert_not_called()


# ── get_all_evaluations ───────────────────────────────────────────────────────


def test_get_all_evaluations_delegates_to_repo(
    service,
    mock_repo,
    saved_evaluation,
):
    mock_repo.get_evaluations.return_value = ([saved_evaluation], 1)

    evaluations, total = service.get_all_evaluations(limit=10, offset=5)

    mock_repo.get_evaluations.assert_called_once_with(10, 5)
    assert total == 1
    assert evaluations[0] == saved_evaluation


def test_get_all_evaluations_empty(service, mock_repo):
    mock_repo.get_evaluations.return_value = ([], 0)

    evaluations, total = service.get_all_evaluations()

    assert total == 0
    assert evaluations == []


# ── get_evaluations_by_ticket ─────────────────────────────────────────────────


def test_get_evaluations_by_ticket_delegates_to_repo(
    service,
    mock_repo,
    saved_evaluation,
):
    mock_repo.get_evaluations_by_ticket_id.return_value = [saved_evaluation]

    result = service.get_evaluations_by_ticket("12345")

    mock_repo.get_evaluations_by_ticket_id.assert_called_once_with("12345")
    assert len(result) == 1
    assert result[0].ticket_id == "12345"


def test_get_evaluations_by_ticket_returns_empty_for_unknown(service, mock_repo):
    mock_repo.get_evaluations_by_ticket_id.return_value = []

    result = service.get_evaluations_by_ticket("unknown-id")

    assert result == []
