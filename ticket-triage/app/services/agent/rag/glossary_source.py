"""Find recurring technical terms in the currently published collections."""

import json
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote

from app.schemas.glossary import Candidate, Evidence
from app.services.agent.rag.document_sync import published_documents
from app.services.agent.rag.requirement_index import load_source
from app.services.interfaces import GlossarySourceInterface

_TERMS = re.compile(r"(?<!\w)[A-Z][A-Z0-9]{1,14}(?:-[A-Z0-9]{1,12})?(?!\w)")
_IGNORE = set("THE AND FOR THIS WITH THEN NOT WHEN FROM OR TO OF IN ON AT IS AN AS BY IF IT NO SHALL "
              "TEST CASE PASS FAIL YES OPEN ID PDF URL HTTP HTTPS HTML N/A NA DO DA DE UM EM AO OU "
              "QUE OS AS COM PARA NÃO SER POR DOS DAS UMA SE NOS NAS SEM DEVE XXX SIM".split())


def candidates(documents, term=None):
    pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.I) if term else _TERMS
    counts = defaultdict(Counter)
    examples = defaultdict(dict)
    fingerprints = defaultdict(sha256)
    for kind, source, body in documents:
        text = " ".join(body.split())
        for match in pattern.finditer(text):
            key = term or match.group()
            if not term and (key in _IGNORE or sum(c.isalpha() for c in key) < 2):
                continue
            counts[key][kind] += 1
            excerpt = text[max(0, match.start() - 130):match.end() + 210]
            fingerprints[key].update(f"{source}:{excerpt}\n".encode())
            sample = examples[key]
            before = text[max(0, match.start() - 2):match.start()]
            after = text[match.end():match.end() + 20]
            score = 3 if before.endswith("(") and after.startswith(")") else (
                2 if re.match(r"\s*(?:[:(–]| - |significa |stands for |is a |é um)", after, re.I) else 1
            )
            if kind == "pdf" and after.startswith(":") and len(re.findall(r"\b[A-Z]{2,}:", text)) >= 3:
                score = 5
            if source in sample and sample[source][2] >= score:
                continue
            same_kind = [(other[2], name) for name, other in sample.items() if other[0] == kind]
            if len(same_kind) >= 3 and source not in sample:
                worst, name = min(same_kind)
                if worst >= score:
                    continue
                del sample[name]
            sample[source] = (kind, excerpt, score)
    results = []
    for key, total in counts.items():
        if not term and sum(total.values()) < 2:
            continue
        selected = []
        seen = set()
        ordered = sorted(examples[key], key=lambda name: -examples[key][name][2])
        for source in ordered:
            kind = examples[key][source][0]
            if kind not in seen:
                selected.append(source)
                seen.add(kind)
        selected.extend(s for s in ordered if s not in selected)
        evidence = [Evidence(source=s, excerpt=examples[key][s][1]) for s in selected[:6]]
        results.append(Candidate(term=key, counts=dict(total), evidence=evidence,
                                 fingerprint=fingerprints[key].hexdigest()))
    return sorted(results, key=lambda c: (-len(c.counts), -sum(c.counts.values()), c.term))


class IndexedGlossarySource(GlossarySourceInterface):
    def __init__(self, settings):
        self.settings = settings
        self._documents = None

    def _collections(self):
        cfg = self.settings
        project = cfg.azure_devops_project
        for record in published_documents(cfg).values():
            yield "pdf", record["collection"]
        try:
            source = load_source(cfg, project)
        except (FileNotFoundError, ValueError):
            source = None
        if source and source.project.casefold() == project.casefold():
            path = Path(cfg.requirement_index_directory) / source.key / "manifest.json"
            if path.exists():
                manifest = json.loads(path.read_bytes())
                if manifest["identity"]["organization"] == cfg.azure_devops_org_url.rstrip("/"):
                    yield "requirement", manifest["collection"]
        for kind, path in [("test", cfg.test_case_manifest), ("defect", cfg.defect_index_manifest)]:
            if Path(path).exists():
                yield kind, json.loads(Path(path).read_bytes())["collection"]

    def documents(self):
        import chromadb

        cfg = self.settings
        client = chromadb.PersistentClient(path=cfg.chroma_persist_directory)
        available = {c.name for c in client.list_collections()}
        project = cfg.azure_devops_project
        prefix = f"{cfg.azure_devops_org_url.rstrip('/')}/{quote(project, safe='')}/_workitems/edit/"
        for kind, name in self._collections():
            if name not in available:
                continue
            collection = client.get_collection(name)
            for offset in range(0, collection.count(), 500):
                batch = collection.get(limit=500, offset=offset, include=["documents", "metadatas"])
                for meta, body in zip(batch["metadatas"], batch["documents"], strict=True):
                    if kind == "pdf":
                        source = f"{name} · p. {meta.get('page', '?')}"
                    else:
                        if kind == "requirement":
                            if meta["project"].casefold() != project.casefold():
                                continue
                        elif not meta["url"].casefold().startswith(prefix.casefold()):
                            continue
                        field = {"requirement": "requirement_id", "test": "case_id", "defect": "defect_id"}[kind]
                        source = f"{kind} #{meta[field]}"
                    yield kind, source, body

    def scan(self, term=None):
        if self._documents is None or term is None:
            self._documents = list(self.documents())
        return candidates(self._documents, term)
