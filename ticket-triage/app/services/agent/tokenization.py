"""Model-specific text counts. Never use LangChain's default GPT-2 fallback."""
import logging
from collections.abc import Callable
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import tiktoken
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)


def byte_size(text: str) -> int:
    return len(text.encode("utf-8"))


@lru_cache(maxsize=4)
def _load(path: Path, digest: str, modified: int, size: int):
    try:
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError("SHA-256")
        tokenizer = Tokenizer.from_buffer(raw)
        tokenizer.no_truncation()
        tokenizer.no_padding()
    except Exception as exc:  # noqa: BLE001 - Rust reports generic exceptions
        # The Rust binding also reports malformed JSON as a generic Exception.
        logger.warning("Tokenizador inválido (%s). Estimativa em bytes UTF-8.", type(exc).__name__)
        return None

    def ids(text: str) -> list[int]:
        return tokenizer.encode(text, add_special_tokens=False).ids

    return ids


def local_encoder(settings) -> Callable[[str], list[int]] | None:
    spec = getattr(settings, "local_tokenizers", {}).get(settings.local_model_name, {})
    try:
        path = Path(spec["path"])
        stat = path.stat()
        return _load(path, spec["sha256"], stat.st_mtime_ns, stat.st_size)
    except (KeyError, OSError, ValueError):
        return None


def text_counter(model) -> Callable[[str], int]:
    if isinstance(model, ChatOllama) and model.custom_get_token_ids is not None:
        return model.get_num_tokens
    if isinstance(model, ChatOpenAI):
        try:
            # Reject an unknown alias before LangChain silently chooses another encoding.
            tiktoken.encoding_for_model(model.tiktoken_model_name or model.model_name)
            model.get_num_tokens("test")
            return model.get_num_tokens
        except (KeyError, ValueError, OSError, ImportError, NotImplementedError) as exc:
            logger.warning("Codificação OpenAI indisponível (%s).", type(exc).__name__)
    logger.warning("Sem tokenizador compatível para %s. Estimativa em bytes UTF-8.",
                   getattr(model, "model", None) or getattr(model, "model_name", "desconhecido"))
    return byte_size
