"""Retrieval service for the synchronized and indexed Azure DevOps defects."""

from pathlib import Path

from app.config import Settings
from app.services.agent.rag.defect_index import DefectIndex, create_defect_index
from app.services.interfaces import DefectRetrieverInterface


class DefectIndexNotReadyError(RuntimeError):
    """Raised when defect retrieval is requested before an index is published."""


class DefectRetriever(DefectRetrieverInterface):
    def __init__(self, settings: Settings, manifest_path: str | Path) -> None:
        self._settings = settings
        self._manifest_path = Path(manifest_path)
        self._index: DefectIndex | None = None

    def search(self, query: str, k: int = 5) -> list[dict]:
        if not self._manifest_path.is_file():
            raise DefectIndexNotReadyError(
                f"Defect index manifest not found: {self._manifest_path}"
            )
        if self._index is None:
            self._index = create_defect_index(self._settings, self._manifest_path)
        return self._index.search(query, k)
