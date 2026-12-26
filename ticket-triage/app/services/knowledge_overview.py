"""Read published manifests and verify that the referenced collections exist."""

import json
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.schemas.knowledge import KnowledgeOverview, SourceView
from app.services.agent.rag.document_sync import manifest_path, published_documents
from app.services.agent.rag.requirement_index import load_source
from app.services.interfaces import GlossaryRepositoryInterface, JobRepositoryInterface
from app.services.knowledge_sync import LABELS


def _read(path):
    return json.loads(Path(path).read_bytes())


class KnowledgeReader:
    def __init__(self, settings, jobs: JobRepositoryInterface, glossary: GlossaryRepositoryInterface):
        self.cfg = settings
        self.jobs = jobs
        self.glossary = glossary

    def _source(self, source, client):
        cfg = self.cfg
        project = cfg.azure_devops_project
        if source == "glossary":
            entries = self.glossary.entries()
            active = sum(e.published is not None for e in entries)
            pending = sum(e.status in ("proposed", "review", "discovered") for e in entries)
            return SourceView(source=source, count=len(entries), status="ready",
                              detail=f"{active} publicados · {pending} para revisar")
        if source == "documents":
            records = published_documents(cfg)
            if not records:
                return SourceView(source=source, detail="Sem coleções configuradas")
            sizes = [client.get_collection(item["collection"]).count() for item in records.values()]
            path = manifest_path(cfg)
            return SourceView(source=source, count=sum(n > 0 for n in sizes),
                              status="ready" if all(sizes) else "missing",
                              synced_at=_read(path)["synced_at"] if path.exists() else None,
                              detail=f"{sum(sizes)} trechos em {len(records)} coleções")
        products = {}
        if source == "requirements":
            spec = load_source(cfg, project)
            data = _read(Path(cfg.requirement_index_directory) / spec.key / "manifest.json")
            identity = data["identity"]
            if identity["organization"] != cfg.azure_devops_org_url.rstrip("/") or identity["source"] != spec.model_dump():
                raise ValueError("Invalid project")
            if identity["model"] != cfg.embedding_model:
                raise ValueError("Embedding model changed")
            counts = Counter()
            for row in data["records"].values():
                counts[f"{row['hierarchy'].split(' > ')[0]} (#{row['product_id']})"] += 1
            products = dict(counts)
            count = len(data["records"])
        elif source == "tests":
            data = _read(cfg.test_case_manifest)
            count = data["count"]
            if data.get("project") not in (None, project):
                raise ValueError("Unexpected project")
            products = data.get("products", {})
            if not products and Path(cfg.test_case_index).exists():
                snapshot = _read(cfg.test_case_index)
                if snapshot["synced_at"] == data["synced_at"]:
                    products = dict(Counter(p for case in snapshot["cases"] for p in case["products"]))
        else:
            data = _read(cfg.defect_index_manifest)
            count = data["count"]
            if project not in data["projects"]:
                raise ValueError("Unexpected project")
        actual = client.get_collection(data["collection"]).count()
        valid = actual == count
        if source == "requirements":
            valid = actual == data["chunk_count"] if "chunk_count" in data else actual >= count
        detail = {"requirements": f"{actual} trechos", "tests": f"Plano #{data.get('plan_id')}",
                  "defects": ", ".join(data.get("projects", []))}[source]
        return SourceView(source=source, count=count, synced_at=data["synced_at"], products=products,
                          status="ready" if valid and actual else "error",
                          detail=detail if valid else "Contagem divergente no Chroma")

    def read(self):
        import chromadb
        policy, next_run = self.jobs.settings()
        checked = {}
        for job in self.jobs.history():
            for source, result in job.results.items():
                if result.get("checked_at"):
                    checked.setdefault(source, datetime.fromisoformat(result["checked_at"]))
        try:
            client = chromadb.PersistentClient(path=self.cfg.chroma_persist_directory)
        except Exception:
            client = None
        rows = []
        for source in LABELS:
            try:
                row = self._source(source, client)
                dates = [d for d in (row.synced_at, checked.get(source)) if d]
                if dates:
                    row.synced_at = max(d if d.tzinfo else d.replace(tzinfo=UTC) for d in dates)
                if row.status == "ready" and not row.synced_at:
                    row.status = "unknown"
                elif row.status == "ready" and row.synced_at < datetime.now(UTC) - timedelta(hours=policy.stale_hours):
                    row.status = "stale"
            except FileNotFoundError:
                row = SourceView(source=source, detail="Carga inicial necessária")
            except Exception:
                row = SourceView(source=source, status="error", detail="Confira a configuração e o índice publicado")
            rows.append(row)
        return KnowledgeOverview(project=self.cfg.azure_devops_project, policy=policy,
                                 next_run=next_run, sources=rows)
