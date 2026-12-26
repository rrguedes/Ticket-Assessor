"""Build and query versioned Chroma indexes of Azure DevOps defects."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from pathlib import Path
from urllib.parse import quote

from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.utils.ticket_utils import normalize_ticket


class DefectDocumentBuilder:
    def __init__(self, org_url: str):
        self._org_url = org_url.rstrip("/")

    def build(self, item: dict) -> tuple[str, dict]:
        fields = item.get("fields", {})
        project = str(item["project"])
        work_item_id = int(item["id"])
        ticket = AzureDevOpsTicketFetcher.to_ticket_data(item)
        content = (
            f"Project: {project}\n"
            f"Created Date: {fields.get('System.CreatedDate', '')}\n"
            f"{normalize_ticket(ticket)}"
        )
        metadata = {
            "defect_id": work_item_id,
            "project": project,
            "title": str(fields.get("System.Title", "")),
            "ticket_type": str(fields.get("System.WorkItemType", "")),
            "state": str(fields.get("System.State", "")),
            "priority": str(ticket.priority or ""),
            "ticket_data": ticket.model_dump_json(),
            "created_at": str(fields.get("System.CreatedDate", "")),
            "url": (
                f"{self._org_url}/{quote(project, safe='')}"
                f"/_workitems/edit/{work_item_id}"
            ),
            "revision": int(item.get("rev", 0)),
            "area_path": str(fields.get("System.AreaPath", "")),
            "iteration_path": str(fields.get("System.IterationPath", "")),
        }
        return content, metadata


class DefectIndex:
    """Publish a complete replacement collection before updating the manifest."""

    def __init__(
        self, store_factory, manifest_path: Path, builder: DefectDocumentBuilder
    ):
        self._store_factory = store_factory
        self._manifest_path = manifest_path
        self._builder = builder

    def rebuild(self, snapshot: dict, batch_size: int = 32, progress=None) -> dict:
        self._validate(snapshot, batch_size)
        collection = f"existing_defects_{uuid.uuid4().hex}"
        store = self._store_factory(collection)
        items = snapshot["work_items"]
        for offset in range(0, len(items), batch_size):
            if progress:
                progress(offset, len(items))
            batch = items[offset : offset + batch_size]
            documents = [self._builder.build(item) for item in batch]
            store.add_texts(
                texts=[document[0] for document in documents],
                metadatas=[document[1] for document in documents],
                ids=[f"{item['project']}:{item['id']}" for item in batch],
            )
        manifest = {
            "collection": collection,
            "synced_at": snapshot["synced_at"],
            "count": len(items),
            "projects": snapshot["projects"],
            "incremental_after": snapshot["incremental_after"],
        }
        self._publish(manifest)
        return manifest

    @staticmethod
    def _validate(snapshot: dict, batch_size: int) -> None:
        if batch_size <= 0:
            raise ValueError("batch_size must be positive")
        items = snapshot["work_items"]
        keys = [(item["project"], int(item["id"])) for item in items]
        if len(set(keys)) != len(keys):
            raise ValueError("Duplicate work item IDs in defect snapshot")
        if any(not item.get("fields") for item in items):
            raise ValueError("Defect snapshot contains an item without fields")

    def _publish(self, manifest: dict) -> None:
        self._manifest_path.parent.mkdir(parents=True, exist_ok=True)
        filename = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=self._manifest_path.parent, delete=False
            ) as file:
                filename = file.name
                json.dump(manifest, file, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(filename, self._manifest_path)
        finally:
            if filename and os.path.exists(filename):
                os.unlink(filename)

    def search(self, query: str, k: int = 5) -> list[dict]:
        if not query.strip() or k <= 0:
            return []
        with self._manifest_path.open(encoding="utf-8") as file:
            manifest = json.load(file)
        if manifest["count"] == 0:
            return []
        store = self._store_factory(manifest["collection"])
        matches = store.similarity_search_with_score(query, k=min(k, manifest["count"]))
        return [
            {
                "content": document.page_content,
                **document.metadata,
                "distance": float(distance),
                "synced_at": manifest["synced_at"],
            }
            for document, distance in matches
        ]


def create_defect_index(settings, manifest_path: str | Path) -> DefectIndex:
    from langchain_chroma import Chroma
    from langchain_ollama import OllamaEmbeddings

    embeddings = OllamaEmbeddings(
        base_url=settings.local_models_base_url, model=settings.embedding_model
    )

    def make_store(name):
        return Chroma(
            collection_name=name,
            embedding_function=embeddings,
            persist_directory=settings.chroma_persist_directory,
        )

    return DefectIndex(
        make_store,
        Path(manifest_path),
        DefectDocumentBuilder(settings.azure_devops_org_url),
    )
