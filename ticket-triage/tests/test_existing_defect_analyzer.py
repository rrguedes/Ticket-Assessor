import json
from unittest.mock import Mock

import pytest
from langchain_core.runnables import RunnableLambda
from pydantic import ValidationError

from app.schemas.ticket import DefectAnalysis
from app.services.agent import existing_defect_analyzer as analyzer


@pytest.mark.asyncio
async def test_empty_analysis_without_model(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(analyzer, "chat_model", factory)
    result = await analyzer.ExistingDefectAnalyzer().analyze("ticket", [])
    factory.assert_not_called()
    assert DefectAnalysis.model_validate_json(result).analysis == []


@pytest.mark.asyncio
@pytest.mark.parametrize("ids", [[88], [12], [88, 88], []])
async def test_analysis_contract_and_candidate_ids(monkeypatch, ids):
    factory = Mock()
    monkeypatch.setattr(analyzer, "chat_model", factory)
    output = DefectAnalysis(
        analysis=[
            dict(defect_id=i, similarity="Alta", justification="Mesmo erro", differences="Versão")
            for i in ids
        ],
        conclusion="Verificar logs.",
    )
    structured = factory.return_value.with_structured_output
    attempts = []
    def respond(prompt):
        attempts.append(prompt.to_string())
        system = prompt.to_messages()[0].content
        assert "Ignore tags administrativas como MSA" in system
        assert "[MSA]" in system
        return output

    structured.return_value = RunnableLambda(respond)
    defects = [dict(project="MRS", defect_id=88, title="[MSA] Mapa", summary="Falha")]
    agent = analyzer.ExistingDefectAnalyzer()
    if ids != [88]:
        assert await agent.analyze("ticket", defects) is None
        assert len(attempts) == 2
        assert "IDs obrigatórios em defect_id: 88" in attempts[1]
        return
    result = json.loads(await agent.analyze("ticket", defects))
    assert result == output.model_dump()
    assert len(attempts) == 1
    structured.assert_called_once_with(DefectAnalysis, method="json_schema")
    factory.assert_called_once_with(
        temperature=0.2,
        ollama_options=dict(repeat_penalty=1.15, repeat_last_n=128, num_predict=1024),
    )


@pytest.mark.asyncio
async def test_retry_accepts_only_complete_corrected_response(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(analyzer, "chat_model", factory)
    responses = iter([[88], [89, 88]])

    def respond(prompt):
        return DefectAnalysis(analysis=[
            dict(defect_id=i, similarity="Baixa", justification="Outro erro", differences="Versão")
            for i in next(responses)
        ], conclusion="Revisar logs.")

    factory.return_value.with_structured_output.return_value = RunnableLambda(respond)
    defects = [dict(project="MRS", defect_id=i, summary="Falha") for i in (88, 89)]
    result = await analyzer.ExistingDefectAnalyzer().analyze("ticket", defects)
    assert [row["defect_id"] for row in json.loads(result)["analysis"]] == [89, 88]


def test_invalid_similarity():
    with pytest.raises(ValidationError, match="similarity"):
        DefectAnalysis(
            analysis=[dict(defect_id=1, similarity="?", justification="Mesmo erro", differences="Versão")],
            conclusion="Verificar logs.",
        )
