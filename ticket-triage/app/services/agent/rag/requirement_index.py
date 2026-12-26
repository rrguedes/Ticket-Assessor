"""Publish immutable Chroma collections with their snapshot in a single manifest."""

import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

from app.schemas.requirement_coverage import RequirementCandidate, RequirementSources
from app.services.agent.rag.hybrid import HybridRanker
from app.services.interfaces import RequirementSearchInterface


def load_source(settings, project):
    sources = RequirementSources.model_validate_json(Path(settings.requirement_sources).read_bytes())
    return sources.resolve(project)


class RequirementDocumentBuilder:
    @staticmethod
    def chunks(record):
        prefix = (f"{record['project']} / {record['hierarchy']}\n"
                  f"{record['requirement_type']} #{record['requirement_id']} {record['title']}\n")
        content = record["content"]
        for start in range(0, len(content), 1800):
            body = content[start:start + 2000]
            text = prefix + body
            yield sha256(text.encode()).hexdigest(), text, body
            if start + 2000 >= len(content):
                break


class RequirementIndex:
    def __init__(self, settings, source, client, embeddings):
        self.ranker = None
        self.client = client
        self.embeddings = embeddings
        self.source = source
        self.path = Path(settings.requirement_index_directory) / source.key / "manifest.json"
        self.identity = {
            "source": source.model_dump(), "model": settings.embedding_model,
            "organization": settings.azure_devops_org_url.rstrip("/"),
        }

    def current(self):
        manifest = json.loads(self.path.read_bytes())
        if manifest["identity"] != self.identity:
            raise ValueError("Requirement index configuration changed. Run full sync.")
        return manifest

    def publish(self, records, previous=None, progress=None):
        name = f"requirements-{self.source.key}-{uuid4().hex}"
        old = self.client.get_collection(previous["collection"]) if previous else None
        target = self.client.create_collection(name)
        generated = 0
        try:
            chunks = {}
            for record in records.values():
                for key, text, body in RequirementDocumentBuilder.chunks(record):
                    metadata = {k: v for k, v in record.items() if k != "content"}
                    metadata["content_hash"] = key
                    chunks[key] = (text, body, metadata)
            keys = list(chunks)
            for offset in range(0, len(keys), 32):
                if progress:
                    progress(offset, len(keys))
                batch = keys[offset:offset + 32]
                vectors = {}
                if old is not None:
                    cached = old.get(ids=batch, include=["embeddings"])
                    vectors.update(zip(cached["ids"], cached["embeddings"]))
                missing = [k for k in batch if k not in vectors]
                if missing:
                    encoded = self.embeddings.embed_documents([chunks[k][0] for k in missing])
                    vectors.update(zip(missing, encoded, strict=True))
                    generated += len(missing)
                target.add(
                    ids=batch, embeddings=[list(vectors[k]) for k in batch],
                    documents=[chunks[k][1] for k in batch],
                    metadatas=[chunks[k][2] for k in batch],
                )
            if target.count() != len(keys):
                raise ValueError("Incomplete requirement index")
            manifest = {
                "identity": self.identity, "collection": name, "records": records,
                "chunk_count": len(keys),
                "synced_at": datetime.now(timezone.utc).isoformat(),
            }
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(f".{name}.tmp")
            temporary.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf8")
            temporary.replace(self.path)
        except Exception:
            self.client.delete_collection(name)
            raise
        return generated

    def search(self, query: str, limit: int) -> list[RequirementCandidate]:
        active = self.current()
        collection = self.client.get_collection(active["collection"])
        count = collection.count()
        if not count or not query.strip() or limit <= 0:
            return []
        if self.ranker:
            query = self.ranker.expand(query)
        result = collection.query(
            query_embeddings=[self.embeddings.embed_query(query)],
            n_results=min(count, max(30, limit * 3) if self.ranker else limit * 3),
        )
        candidates = {}
        rows = zip(result["metadatas"][0], result["documents"][0], result["distances"][0], strict=True)
        if self.ranker:
            rows = self.ranker.rank(active["collection"], collection, count, query, rows,
                                    "requirement_id", limit)
        for meta, body, _ in rows:
            if meta["project"] != self.source.project:
                raise ValueError("Requirement project mismatch")
            item_id = meta["requirement_id"]
            if item_id in candidates:
                continue
            project = quote(meta["project"], safe="")
            url = f"{self.identity['organization']}/{project}/_workitems/edit/{item_id}"
            candidates[item_id] = RequirementCandidate(**meta, url=url, content=body)
            if len(candidates) == limit:
                break
        return list(candidates.values())


def create_requirement_index(settings, source):
    import chromadb
    from langchain_ollama import OllamaEmbeddings

    return RequirementIndex(
        settings, source, chromadb.PersistentClient(path=settings.chroma_persist_directory),
        OllamaEmbeddings(base_url=settings.local_models_base_url, model=settings.embedding_model),
    )


class WorkItemRequirementRetriever(RequirementSearchInterface):
    def __init__(self, settings, *, hybrid=False):
        self.settings = settings
        self.hybrid = hybrid
        self.rankers = {}

    def search(self, project, query):
        project = project or self.settings.azure_devops_project
        source = load_source(self.settings, project)
        if source.project.casefold() != project.casefold():
            raise ValueError("Expected Azure project name")
        index = create_requirement_index(self.settings, source)
        if self.hybrid:
            index.ranker = self.rankers.setdefault(
                source.key, HybridRanker(self.settings.scenario_glossaries.get(source.project))
            )
        return index.search(query, self.settings.requirement_candidate_limit)
