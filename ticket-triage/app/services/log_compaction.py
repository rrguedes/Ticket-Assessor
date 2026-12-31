"""Sample repetitive timestamped events without interpreting product-specific levels."""

import re
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass


_HEADER = re.compile(
    r"^\s*(?P<prefix>[\w.-]{1,24}\s*:\s*)?\[?"
    r"(?:\d{1,4}[-/]\d{1,2}[-/]\d{1,4}[ T])?"
    r"\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?\]?(?=[:\s|])"
)
_FIELD = re.compile(r"^\s*[\w.-]+(?: [\w.-]+){0,5}:\s+.{1,160}$")
_VARIABLE = re.compile(r"\b(?:0x[\da-fA-F]+|\d+(?:\.\d+)?)\b")


@dataclass(frozen=True)
class _Event:
    start: int
    end: int
    template: str


def _blocks(lines: list[str]) -> Iterator[list[_Event]]:
    block = []
    i = 0
    while i < len(lines):
        header = _HEADER.match(lines[i])
        if not header:
            if len(block) >= 6:
                yield block
            block = []
            i += 1
            continue
        start = i
        body = (header["prefix"] or "") + lines[i][header.end():]
        i += 1
        while i < len(lines) and not _HEADER.match(lines[i]) and _FIELD.fullmatch(lines[i].rstrip()):
            body += lines[i]
            i += 1
        block.append(_Event(start, i, _VARIABLE.sub("#", body).strip()))
    if len(block) >= 6:
        yield block


def _sample(block: list[_Event], stride: int) -> Iterator[_Event]:
    counts = Counter(event.template for event in block)
    seen = Counter()
    protected = set()
    for i, event in enumerate(block):
        if counts[event.template] <= 2:
            protected.update((i - 1, i, i + 1))
    for i, event in enumerate(block):
        key = event.template
        index = seen[key]
        seen[key] += 1
        if i not in protected and index % stride and seen[key] < counts[key]:
            yield event


_OMISSION = "[{} evento(s) de log omitido(s)]"


def is_omission(line: str) -> bool:
    count = line[1:].partition(" ")[0]
    return count.isdecimal() and line == _OMISSION.format(count)


def _render(lines: list[str], omitted: Iterator[_Event]) -> str:
    output = []
    cursor = 0
    pending = 0
    for event in omitted:
        if event.start > cursor:
            if pending:
                output.append(_OMISSION.format(pending) + "\n")
            output.extend(lines[cursor:event.start])
            pending = 0
        pending += 1
        cursor = event.end
    if pending:
        output.append(_OMISSION.format(pending) + "\n")
    output.extend(lines[cursor:])
    return "".join(output)


def compact_logs(text: str, budget: int, measure: Callable[[str], int]) -> str:
    """Keep the least aggressive sample that fits, or the shortest safe candidate."""
    best_size = measure(text)
    if best_size <= budget:
        return text
    lines = text.splitlines(keepends=True)
    blocks = list(_blocks(lines))
    if not blocks:
        return text
    best = text
    for stride in (2, 4, 8, len(lines)):
        candidate = _render(lines, (e for block in blocks for e in _sample(block, stride)))
        size = measure(candidate)
        if size < best_size:
            best, best_size = candidate, size
        if best_size <= budget:
            break
    return best
