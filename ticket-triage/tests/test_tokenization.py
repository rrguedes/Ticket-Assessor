import logging
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_openai import ChatOpenAI
from tokenizers import Tokenizer, models, pre_tokenizers

from app.schemas.requirement_coverage import RequirementCandidate
from app.services.agent import chat, tokenization
from app.services.agent.requirement_coverage_analyzer import _inputs


def settings(path, digest):
    return SimpleNamespace(
        use_local_models=True, local_model_name="example:1",
        local_models_base_url="http://localhost:11434",
        local_tokenizers={"example:1": {"path": str(path), "sha256": digest}},
    )


def test_factory_counts_ids_without_truncation_and_caches(tmp_path, monkeypatch):
    path = tmp_path / "tokenizer.json"
    tokenizer = Tokenizer(models.WordLevel({"?": 0, "trem": 1, "parou": 2}, unk_token="?"))
    tokenizer.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer.enable_truncation(max_length=1)
    tokenizer.save(str(path))
    cfg = settings(path, sha256(path.read_bytes()).hexdigest())
    monkeypatch.setattr(chat, "get_settings", lambda: cfg)
    model = chat.chat_model()
    assert model.custom_get_token_ids is chat.chat_model().custom_get_token_ids
    assert model.get_token_ids("trem parou") == [1, 2]
    assert tokenization.text_counter(model)("trem parou") == 2
    assert tokenization.text_counter(model)("") == 0
    cfg.local_model_name = "other:1"
    assert chat.chat_model().custom_get_token_ids is None


@pytest.mark.parametrize("case", ["missing", "invalid", "digest"])
def test_fallback_without_gpt2(tmp_path, monkeypatch, caplog, case):
    path = tmp_path / "bad.json"
    if case != "missing":
        path.write_bytes(b"invalid")
    cfg = settings(path, "wrong" if case == "digest" else sha256(b"invalid").hexdigest())
    monkeypatch.setattr(chat, "get_settings", lambda: cfg)
    with caplog.at_level(logging.WARNING):
        model = chat.chat_model()
        assert model.custom_get_token_ids is None
        assert tokenization.text_counter(model)("ação") == len("ação".encode())
    assert "bytes UTF-8" in caplog.text


def test_native_openai_and_unknown_alias(monkeypatch):
    model = ChatOpenAI(model="gpt-4o", api_key="test")
    monkeypatch.setattr(tokenization.tiktoken, "encoding_for_model", Mock(return_value=object()))
    monkeypatch.setattr(ChatOpenAI, "get_num_tokens", lambda self, value: 7)
    assert tokenization.text_counter(model)("texto") == 7
    tokenization.tiktoken.encoding_for_model.side_effect = KeyError()
    assert tokenization.text_counter(model)("ação") == 6


def test_preserve_complete_ticket_and_candidates_when_tokens_fit():
    candidates = [RequirementCandidate(
        requirement_id=i, content="trem " * 400, state="Active", revision=1, title="Trem",
        project="Example", requirement_type="Requirement", url="", hierarchy="Product",
    ) for i in range(1, 11)]
    ticket = "ação " * 1450
    def measure(text):
        return len(text.split())

    assert _inputs(ticket, candidates, 24576)[1] < 10
    inputs, count = _inputs(ticket, candidates, 24576, measure)
    assert count == 10 and inputs["ticket"] == ticket
    inputs, count = _inputs(ticket, candidates, 1200, measure)
    assert 0 < count < 10
    assert measure(inputs["ticket"]) + measure(inputs["items"]) <= 1200
