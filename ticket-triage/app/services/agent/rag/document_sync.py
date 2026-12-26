"""Publish all configured PDFs together, keeping the previous collections readable."""

import json
import re
import unicodedata
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from app.services.agent.rag.document_loader import PDFDocumentLoaderRAGService


def collection_name(filename: str) -> str:
    normalized = unicodedata.normalize("NFKD", Path(filename).stem.lower())
    ascii_name = "".join(c for c in normalized if not unicodedata.combining(c))
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return "pdf-" + (slug[:59].rstrip("-") or "arquivo")


def manifest_path(settings):
    scope = settings.azure_devops_org_url.rstrip("/") + "/" + settings.azure_devops_project
    return Path(settings.knowledge_pdf_directory) / f"pdf-{sha256(scope.encode()).hexdigest()[:20]}.json"


def published_documents(settings):
    path = manifest_path(settings)
    records = json.loads(path.read_bytes())["files"] if path.exists() else {}
    names = settings.glossary_pdf_collections.get(settings.azure_devops_project, [])
    return {name: records.get(name, {"collection": name}) for name in names}


def sync_documents(settings, mode, progress):
    root = Path(settings.knowledge_pdf_directory)
    files = {collection_name(p.name): p for p in root.glob("*.pdf") if p.is_file()}
    records = published_documents(settings)
    if not records or not records.keys() <= files.keys():
        raise FileNotFoundError("Configured PDFs unavailable")
    changed = 0
    for index, (name, record) in enumerate(records.items()):
        file = files[name]
        digest = sha256(file.read_bytes()).hexdigest()
        progress(index, len(records))
        if mode == "incremental" and record.get("digest") == digest and record.get("model") == settings.embedding_model:
            continue
        collection = f"{name}-{uuid4().hex}"
        loader = PDFDocumentLoaderRAGService(str(file), collection)
        loader.load_and_process_document()
        if sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError("PDF changed during indexing")
        records[name] = dict(collection=collection, digest=digest, model=settings.embedding_model)
        changed += 1
    path = manifest_path(settings)
    temporary = path.with_suffix(f".{uuid4().hex}.tmp")
    temporary.write_text(json.dumps({"files": records, "synced_at": datetime.now(UTC).isoformat()}),
                         encoding="utf-8")
    temporary.replace(path)
    return {"count": len(records), "changed": changed}
