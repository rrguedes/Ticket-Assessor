"""Retrieval service for the synchronized and indexed test cases."""

from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.services.agent.rag.test_case_index import (
    TestCaseIndex,
    create_test_case_index,
)
from app.services.interfaces import TestCaseRetrieverInterface


class TestCaseRetriever(TestCaseRetrieverInterface):
    """Search the published test-case index using the configured embeddings."""

    def __init__(self, settings: Settings, manifest_path: str | Path) -> None:
        self._settings = settings
        self._manifest_path = Path(manifest_path)
        self._index: TestCaseIndex | None = None

    def search(self, query: str, k: int = 5) -> list[dict]:
        if self._index is None:
            self._index = create_test_case_index(self._settings, self._manifest_path)
        return self._index.search(query, k)
