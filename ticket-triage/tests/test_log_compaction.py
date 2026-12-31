import re
from unittest.mock import Mock

from langchain_core.messages import AIMessage

from app.services.agent import ticket_summarizer_agent as summary
from app.services.log_compaction import compact_logs


def events(count=40):
    return [
        f"XYZ :31/12/2026 12:04:05.{i:03}:MOD_A:Train position: {i}\nSpeed: {i}\n"
        for i in range(count)
    ]


def test_preserves_small_inputs_and_ambiguous_blocks():
    text = "".join(events())
    assert compact_logs(text, len(text), len) == text
    for text in ("".join(events(5)), "Passo 1: executar comando\n" * 50,
                 "12:00:01 Mensagem\nTexto narrativo\n" * 30):
        assert compact_logs(text, 1, len) == text


def test_multiline_events_keep_rare_neighbors_order_and_narrative():
    rows = events()
    rows[19] = "12:04:05.019 MSG Authority rejected\n"
    text = "Relato inicial\n" + "".join(rows) + "Observação final\n"
    result = compact_logs(text, 1, len)
    assert result.startswith("Relato inicial\n" + rows[0])
    assert result.endswith(rows[-1] + "Observação final\n")
    assert "".join(rows[18:21]) in result
    assert result.count("Speed:") == result.count("Train position:")
    omitted = sum(map(int, re.findall(r"\[(\d+) evento", result)))
    assert omitted == len(rows) - sum(row in result for row in rows) > 0


def test_preserves_narrative_between_separate_blocks():
    logs = "".join(events())
    middle = "A licença continua ativa após a falha.\n"
    result = compact_logs(logs + middle + logs, len(logs), len)
    assert middle in result
    assert len(result) <= len(logs)
    assert all("omitido" in section for section in result.split(middle))


def test_summary_compacts_only_model_input(sample_ticket, monkeypatch):
    original = "".join(events(900))
    ticket = sample_ticket.model_copy(update={"description": original})
    monkeypatch.setattr(summary, "_summary_model", lambda: Mock(num_ctx=32768))
    monkeypatch.setattr("app.services.agent.context_budget.text_counter", lambda model: len)
    invoke = Mock(return_value={"messages": [AIMessage(content="Resumo")]})
    monkeypatch.setattr(summary, "create_agent", Mock(return_value=Mock(invoke=invoke)))
    agent = summary.TicketSummarizerAgent()
    agent.run_agent(ticket)
    text = invoke.call_args.args[0]["messages"][0]["content"]
    assert "omitido" in text
    assert len(text) + len(agent._SYSTEM_PROMPT) <= 32768 - 8192
    assert ticket.description == original
    invoke.assert_called_once()
