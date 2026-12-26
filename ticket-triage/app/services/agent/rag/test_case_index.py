"""Build and search versioned indexes of synchronized test cases."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from pathlib import Path
from urllib.parse import quote


class TestCaseDocumentBuilder:
    """Convert a normalized case into searchable text and source metadata."""

    def __init__(self, org_url: str, project: str):
        self._work_item_url = (
            f"{org_url.rstrip('/')}/{quote(project, safe='')}/_workitems/edit"
        )

    def build(self, case: dict, plan_id: int) -> tuple[str, dict]:
        lines = [f"Título: {case.get('title', '')}"]
        for key, label in (
            ("description", "Descrição"),
            ("purpose", "Objetivo"),
            ("preconditions", "Pré-condições"),
            ("environment_details", "Ambiente"),
            ("repro_steps", "Reprodução"),
        ):
            if case.get(key):
                lines.append(f"{label}: {case[key]}")
        for number, step in enumerate(case.get("steps", []), 1):
            if step.get("type") == "shared_steps":
                lines.append(
                    f"Passo {number}: passos compartilhados {step.get('ref', '')} (não expandidos)"
                )
            elif step.get("type") == "unknown":
                lines.append(f"Passo {number}: conteúdo não interpretado")
            else:
                lines.append(
                    f"Passo {number}: {step.get('action', '')}\nResultado esperado: {step.get('expected_result', '')}"
                )
        case_id = int(case["id"])
        metadata = {
            "case_id": case_id,
            "title": str(case.get("title", "")),
            "plan_id": plan_id,
            "products": ",".join(sorted(case["products"])),
            "suite_ids": ",".join(map(str, sorted(case["suite_ids"]))),
            "url": f"{self._work_item_url}/{case_id}",
            "revision": int(case.get("revision", case.get("rev", 0))),
        }
        return "\n".join(lines), metadata


class TestCaseIndex:
    """Publish a new collection only after all its documents have been indexed."""

    def __init__(
        self, store_factory, manifest_path: Path, builder: TestCaseDocumentBuilder
    ):
        self.ranker = None
        self._store_factory = store_factory
        self._manifest_path = manifest_path
        self._builder = builder

    def rebuild(self, snapshot: dict, batch_size: int = 32, progress=None) -> dict:
        self._validate(snapshot, batch_size)
        name = f"test_cases_{uuid.uuid4().hex}"
        store = self._store_factory(name)
        cases = snapshot["cases"]
        for offset in range(0, len(cases), batch_size):
            if progress:
                progress(offset, len(cases))
            self._index_batch(
                store, cases[offset : offset + batch_size], snapshot["plan_id"]
            )
        return self.publish_snapshot(name, snapshot)

    def publish_snapshot(self, name: str, snapshot: dict) -> dict:
        manifest = {
            "collection": name,
            "plan_id": snapshot["plan_id"],
            "synced_at": snapshot["synced_at"],
            "count": len(snapshot["cases"]),
            "products": snapshot.get("products", {}),
            "project": snapshot.get("project"),
            "embedding_model": snapshot.get("embedding_model"),
        }
        self._publish(manifest)
        return manifest

    def incremental(self, snapshot, client, embeddings, previous, progress):
        """Copy matching vectors to a staged collection and omit removed case IDs."""
        self._validate(snapshot, 32)
        old = client.get_collection(previous["collection"])
        name = f"test_cases_{uuid.uuid4().hex}"
        target = client.create_collection(name)
        cases = snapshot["cases"]
        generated = 0
        try:
            for offset in range(0, len(cases), 32):
                progress(offset, len(cases))
                batch = cases[offset:offset + 32]
                ids = [str(case["id"]) for case in batch]
                docs = [self._builder.build(case, snapshot["plan_id"]) for case in batch]
                cached = old.get(ids=ids, include=["documents", "embeddings"])
                prior = {key: (text, vector) for key, text, vector in zip(
                    cached["ids"], cached["documents"], cached["embeddings"], strict=True
                )}
                vectors = {key: list(prior[key][1]) for key, doc in zip(ids, docs)
                           if key in prior and prior[key][0] == doc[0]}
                missing = {key: doc[0] for key, doc in zip(ids, docs) if key not in vectors}
                if missing:
                    vectors.update(zip(missing, embeddings.embed_documents(list(missing.values())), strict=True))
                    generated += len(missing)
                target.add(ids=ids, documents=[d[0] for d in docs], metadatas=[d[1] for d in docs],
                           embeddings=[vectors[key] for key in ids])
            if target.count() != len(cases):
                raise ValueError("Incomplete test index")
            self.publish_snapshot(name, snapshot)
        except Exception:
            client.delete_collection(name)
            raise
        return generated

    @staticmethod
    def _validate(snapshot: dict, batch_size: int) -> None:
        if batch_size <= 0:
            raise ValueError("batch_size must be positive")
        cases = snapshot["cases"]
        if not cases:
            raise ValueError("Cannot publish an empty test case index")
        ids = [case["id"] for case in cases]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate test case IDs")
        if any("id" not in case or case.get("steps_error") for case in cases):
            raise ValueError("Snapshot contains unnormalized cases or invalid steps")

    def _index_batch(self, store, cases: list[dict], plan_id: int) -> None:
        documents = [self._builder.build(case, plan_id) for case in cases]
        store.add_texts(
            texts=[doc[0] for doc in documents],
            metadatas=[doc[1] for doc in documents],
            ids=[str(case["id"]) for case in cases],
        )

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
        store = self._store_factory(manifest["collection"])
        if self.ranker:
            query = self.ranker.expand(query)
        count = manifest["count"]
        if not count:
            return []
        matches = store.similarity_search_with_score(query, k=min(max(30, k) if self.ranker else k, count))
        rows = [(doc.metadata, doc.page_content, float(distance)) for doc, distance in matches]
        if self.ranker:
            rows = self.ranker.rank(manifest["collection"], store, count, query, rows, "case_id", k)
        return [
            {
                "content": body,
                **metadata,
                "distance": distance,
                "synced_at": manifest["synced_at"],
            }
            for metadata, body, distance in rows
        ]


def create_test_case_index(settings, manifest_path: Path) -> TestCaseIndex:
    """Connect to the same Chroma and Ollama configuration as requirements retrieval."""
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

    return TestCaseIndex(
        make_store,
        manifest_path,
        TestCaseDocumentBuilder(
            settings.azure_devops_org_url, settings.azure_devops_project
        ),
    )
