"""Retrieval service for the synchronized and indexed test cases."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from app.config import Settings
from app.services.agent.rag.hybrid import HybridRanker
from app.services.agent.rag.test_case_index import (
    TestCaseIndex,
    create_test_case_index,
)
from app.services.interfaces import TestCaseRetrieverInterface


class TestCaseRetriever(TestCaseRetrieverInterface):
    """Search the published test-case index using the configured embeddings."""

    def __init__(self, settings: Settings, manifest_path: str | Path, *, hybrid=False) -> None:
        self._hybrid = hybrid
        self._settings = settings
        self._manifest_path = Path(manifest_path)
        self._index: TestCaseIndex | None = None

    def search(self, query: str, k: int = 5) -> list[dict]:
        if self._index is None:
            self._index = create_test_case_index(self._settings, self._manifest_path)
            if self._hybrid:
                self._index.ranker = HybridRanker(
                    self._settings.scenario_glossaries.get(self._settings.azure_devops_project)
                )
        rows = self._index.search(query, k)
        if self._hybrid:
            org = self._settings.azure_devops_org_url.rstrip("/")
            project = quote(self._settings.azure_devops_project, safe="")
            prefix = f"{org}/{project}/_workitems/edit/".casefold()
            if any(not row["url"].casefold().startswith(prefix) for row in rows):
                raise ValueError("Unexpected project in test index")
        return rows
