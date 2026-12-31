"""Budget the rendered chat messages while sampling only raw log fields."""

import asyncio
import json
import logging
from collections.abc import Callable

from app.services.agent.chat import OLLAMA_CONTEXT
from app.services.agent.tokenization import byte_size, text_counter
from app.services.log_compaction import compact_logs

logger = logging.getLogger(__name__)


class ContextBudgetError(ValueError):
    """The available evidence cannot be reduced safely to fit the model."""


def input_budget(model) -> int:
    window = getattr(model, "num_ctx", None)
    if not isinstance(window, int) or window <= 0:
        window = OLLAMA_CONTEXT
    predict = getattr(model, "num_predict", None)
    reserve = max(8192, predict + 4096) if isinstance(predict, int) else 8192
    return max(0, window - reserve)


async def fit_inputs(model, prompt, inputs: dict[str, str], *editable: str) -> dict[str, str]:
    """Measure the system and user templates, sampling only designated raw fields."""
    def prepare():
        system, _ = prompt.format_messages(**inputs)
        fields = {key: inputs[key] for key in editable}
        selected = fit_fields(
            model, system.content, fields,
            lambda values: prompt.format_messages(**{**inputs, **values})[1].content,
        )
        return {**inputs, **selected}

    return await asyncio.to_thread(prepare)


def fit_prompt(model, system: str, fields: dict[str, str],
               render: Callable[[dict[str, str]], str]) -> str:
    return render(fit_fields(model, system, fields, render))


def fit_fields(model, system: str, fields: dict[str, str],
               render: Callable[[dict[str, str]], str]) -> dict[str, str]:
    """Return the selected raw fields so callers can also build citation indexes."""
    budget = input_budget(model)
    try:
        return _fit(fields, render, system, budget, text_counter(model))
    except ContextBudgetError:
        raise
    except ValueError:
        logger.warning("Tokenização recusada. Estimativa em bytes UTF-8.")
        return _fit(fields, render, system, budget, byte_size)


def _fit(fields, render, system, budget, count):
    instructions = count(system)
    original = size = instructions + count(render(fields))
    if size <= budget:
        return fields

    current = fields.copy()
    for key in sorted(fields, key=lambda k: len(fields[k]), reverse=True):
        if "\n" not in fields[key]:
            continue

        def cost(candidate: str, field: str = key) -> int:
            return instructions + count(render({**current, field: candidate}))

        current[key] = compact_logs(fields[key], budget, cost)
        size = instructions + count(render(current))
        if size <= budget:
            break

    logger.info("Contexto textual: original=%d final=%d limite=%d", original, size, budget)
    if size > budget:
        raise ContextBudgetError(
            "O conteúdo excede o contexto disponível. "
            "Reduza as evidências ou use uma janela de contexto maior."
        )
    return current


def fit_json(model, system: str, payload: dict, field: str, prefix: str = "") -> str:
    """Drafts carry evidence directly and reviews nest it in context."""
    context = payload.get("context", payload)

    def render(fields: dict[str, str]) -> str:
        updated = {**context, field: fields}
        data = {**payload, "context": updated} if "context" in payload else updated
        return prefix + json.dumps(data, ensure_ascii=False)

    return fit_prompt(model, system, context[field], render)
