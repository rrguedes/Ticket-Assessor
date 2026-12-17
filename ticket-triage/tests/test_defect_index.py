import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

from app.services.agent.rag.defect_index import DefectDocumentBuilder, DefectIndex
from app.services.defect_retriever import DefectIndexNotReadyError, DefectRetriever


class FakeStore:
    def __init__(self, fail=False):
        self.rows = {}
        self.fail = fail

    def add_texts(self, texts, metadatas, ids):
        if self.fail:
            raise RuntimeError("embedding failed")
        for text, metadata, item_id in zip(texts, metadatas, ids):
            self.rows[item_id] = (text, metadata)

    def similarity_search_with_score(self, query, k):
        return [
            (SimpleNamespace(page_content=text, metadata=metadata), 0.2)
            for text, metadata in list(self.rows.values())[:k]
        ]


def snapshot(item_id=45, project="MRS"):
    return {
        "synced_at": "2026-12-14T12:00:00Z",
        "projects": ["MRS", "RUMO"],
        "incremental_after": {"MRS": "2026-12-14T11:00:00Z"},
        "work_items": [
            {
                "id": item_id,
                "project": project,
                "rev": 3,
                "comments": ["Falha reproduzida no ambiente de teste."],
                "fields": {
                    "System.Title": "CAD falha ao carregar o mapa",
                    "System.Description": "<p>O mapa fica em branco.</p>",
                    "System.WorkItemType": "Bug",
                    "System.State": "Closed",
                    "System.CreatedDate": "2024-06-02T10:00:00Z",
                    "System.AreaPath": "RUMO\\RUMO-MVP\\IVOC Stabilization TWC",
                    "System.IterationPath": "RUMO\\RUMO-MVP\\IVOC Stabilization TWC",
                    "Microsoft.VSTS.TCM.ReproSteps": "<p>Abrir o CAD.</p>",
                },
            }
        ],
    }


def test_defect_index_search_returns_project_and_source_url():
    with TemporaryDirectory() as temp:
        manifest_path = Path(temp) / "manifest.json"
        stores = {}
        index = DefectIndex(
            lambda name: stores.setdefault(name, FakeStore()),
            manifest_path,
            DefectDocumentBuilder("https://dev.azure.com/example"),
        )

        manifest = index.rebuild(snapshot())
        results = index.search("CAD mapa")

        assert manifest["count"] == 1
        assert results[0]["project"] == "MRS"
        assert results[0]["defect_id"] == 45
        assert results[0]["url"].endswith("/MRS/_workitems/edit/45")
        assert "Falha reproduzida" in results[0]["content"]
        assert "Description: O mapa fica em branco." in results[0]["content"]
        ticket = json.loads(results[0]["ticket_data"])
        assert ticket["ticket_id"] == "45"
        assert ticket["description"] == "O mapa fica em branco."
        assert ticket["comments"] == ["Falha reproduzida no ambiente de teste."]


def test_failed_rebuild_keeps_published_manifest():
    with TemporaryDirectory() as temp:
        manifest_path = Path(temp) / "manifest.json"
        stores = {}
        fail = False

        def factory(name):
            if name not in stores:
                stores[name] = FakeStore(fail=fail)
            return stores[name]

        index = DefectIndex(
            factory,
            manifest_path,
            DefectDocumentBuilder("https://dev.azure.com/example"),
        )
        original = index.rebuild(snapshot())
        fail = True

        with pytest.raises(RuntimeError, match="embedding failed"):
            index.rebuild(snapshot(item_id=46))

        assert (
            json.loads(manifest_path.read_text())["collection"]
            == original["collection"]
        )


def test_defect_retrieval_reports_missing_index():
    with TemporaryDirectory() as temp:
        retriever = DefectRetriever(None, Path(temp) / "missing-manifest.json")

        with pytest.raises(DefectIndexNotReadyError, match="manifest not found"):
            retriever.search("CAD")
