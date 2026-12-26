import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.runnables import RunnableLambda
from ollama import ResponseError

from app.schemas.ticket import TestCaseAnalysis as Report, TestCaseExcerpt as Case
from app.services.agent import existing_test_case_analyzer as module
from app.services.ticket_service import TicketTriageService


@pytest.mark.parametrize(
    "scenarios, expected",
    [(["Reação após exceder o limite"], "Parcial"), ([], "Inconclusiva")],
)
def test_historical_total_with_gaps_is_not_complete(saved_evaluation, scenarios, expected):
    from app.schemas.ticket import EvaluationResponse

    case = dict(
        test_case_id=744441, similarity="Média", coverage="Total",
        justification="Verifica a reação posterior.",
        covered_scenarios=scenarios,
        coverage_gaps=["Bloqueio inicial", "Fast Route"],
    )
    original = dict(analysis=[case], overall_coverage="Total", conclusion="Completa")
    payload = saved_evaluation.model_dump()
    payload.update(test_case_analysis=original, test_case_coverage="Completa")
    result = EvaluationResponse.model_validate(payload)
    assert result.test_case_analysis.analysis[0].coverage == expected
    assert result.test_case_analysis.overall_coverage == expected
    assert result.test_case_coverage == result.test_case_analysis.conclusion != "Completa"
    assert case["coverage"] == "Total"


def test_another_complete_case_can_cover_the_gaps():
    case = dict(
        similarity="Alta", coverage="Total", justification="Verifica bloqueio.",
        covered_scenarios=["Bloqueio"], coverage_gaps=[],
    )
    report = Report(
        analysis=[dict(case, test_case_id=1, coverage_gaps=["Alerta"]),
                  dict(case, test_case_id=2, covered_scenarios=["Bloqueio", "Alerta"])],
        overall_coverage="Total", conclusion="Completa",
    )
    assert [c.coverage for c in report.analysis] == ["Parcial", "Total"]
    assert report.overall_coverage == "Total"


@pytest.mark.asyncio
async def test_no_candidates_skips_inference(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(module, "chat_model", factory)
    result = await module.ExistingTestCaseAnalyzer().analyze("ticket", [])
    factory.assert_not_called()
    assert result.overall_coverage == "Inconclusiva"
    assert not result.analysis


@pytest.mark.asyncio
@pytest.mark.parametrize("ids", [[2, 1], [1, 1], [1], [1, 3], None])
async def test_individual_coverage_and_validation(monkeypatch, ids):
    factory = Mock()
    monkeypatch.setattr(module, "chat_model", factory)
    cases = [
        Case(case_id=i, title="Mapa", products=["CBL"], url="", content=f"Step {i}")
        for i in (1, 2)
    ]
    calls = []

    def respond(prompt):
        calls.append(prompt.to_messages()[-1].content)
        if ids is None:
            raise ResponseError("token repeat limit reached", -1)
        return Report(
            analysis=[
                dict(
                    test_case_id=i,
                    similarity="Alta",
                    coverage="Total" if i == 2 else "Parcial",
                    covered_scenarios=["Mapa"],
                    coverage_gaps=[],
                    justification="Mesmo mapa",
                )
                for i in ids
            ],
            overall_coverage="Parcial",
            conclusion="Partial",
        )

    factory.return_value.with_structured_output.return_value = RunnableLambda(respond)
    report = await module.ExistingTestCaseAnalyzer().analyze("ticket", cases)
    assert len(calls) == 1
    assert all(s in calls[0] for s in ["Step 1", "Step 2", "CBL", "ticket"])
    if ids == [2, 1]:
        assert report.overall_coverage == "Total"
        assert report.analysis[1].coverage == "Parcial"
        assert report.analysis[1].similarity == "Alta"
    else:
        assert not report.analysis
        assert report.overall_coverage == "Inconclusiva"


@pytest.mark.asyncio
async def test_both_analyzers_run_concurrently(
    sample_ticket,
    good_evaluation,
    saved_evaluation,
):
    barrier = asyncio.Barrier(3)
    mock_fetcher = AsyncMock()
    mock_evaluator = AsyncMock()
    mock_repo = Mock()

    async def analyze_cases(ticket, cases):
        await barrier.wait()
        return Report(
            analysis=[], overall_coverage="Inconclusiva", conclusion="No cases"
        )

    async def analyze_defects(ticket, defects):
        await barrier.wait()
        return "No defects"

    mock_fetcher.fetch_ticket.return_value = sample_ticket
    mock_repo.save_evaluation.return_value = saved_evaluation
    async def evaluate_quality(ticket, **kwargs):
        await barrier.wait()
        return good_evaluation

    mock_evaluator.run_agent.side_effect = evaluate_quality
    service = TicketTriageService(
        ticket_fetcher=mock_fetcher,
        ai_evaluator=mock_evaluator,
        evaluation_repo=mock_repo,
        summarizer=Mock(run_agent=Mock(return_value="Ticket")),
        test_case_retriever=Mock(search=Mock(return_value=[])),
        defect_retriever=Mock(search=Mock(return_value=[])),
        test_case_analyzer=Mock(analyze=AsyncMock(side_effect=analyze_cases)),
        defect_analyzer=Mock(analyze=AsyncMock(side_effect=analyze_defects)),
    )
    async with asyncio.timeout(3):
        await service.evaluate_ticket(
            "12345", check_test_cases=True, check_existing_defects=True
        )
    context = mock_evaluator.run_agent.await_args.kwargs
    assert set(context) == {"ticket_type", "has_acceptance", "original_fields"}
    assert mock_repo.save_evaluation.call_args.kwargs["existing_defect_analysis"] == "No defects"
