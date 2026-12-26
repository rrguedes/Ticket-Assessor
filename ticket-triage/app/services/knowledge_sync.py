"""Orchestrate published indexes using the same services as the command line."""

import json
import logging
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.schemas.glossary import Extraction
from app.services.agent.rag.document_sync import sync_documents
from app.services.agent.rag.test_case_index import create_test_case_index
from app.services.defect_sync import sync_defects
from app.services.interfaces import JobHandlerInterface
from app.services.requirement_sync import sync_requirements
from app.services.test_plan_sync import TestPlanSync

logger = logging.getLogger(__name__)
LABELS = {
    "requirements": "Requisitos", "tests": "Casos de teste", "defects": "Defeitos",
    "documents": "Documentos", "glossary": "Glossário",
}


def failure_message(exc):
    if isinstance(exc, FileNotFoundError):
        return "Confira os arquivos de origem e execute uma carga completa."
    if isinstance(exc, httpx.HTTPStatusError):
        return f"Serviço externo retornou HTTP {exc.response.status_code}. Verifique o acesso."
    if isinstance(exc, httpx.RequestError):
        return "Serviço externo indisponível. Confira Azure DevOps e Ollama."
    if "confirm-removals" in str(exc):
        return "Remoções pendentes. Revise os IDs com o comando sync_requirements antes de confirmar."
    if "suite named" in str(exc):
        return "Suíte ausente ou duplicada. Confira o plano e os nomes."
    if "full sync" in str(exc).lower() or "incremental" in str(exc).lower():
        return "Sem base incremental compatível. Execute uma carga completa."
    if isinstance(exc, ValueError):
        return "Dados inválidos ou incompletos. Confira o escopo e os índices."
    return f"Sincronização interrompida ({type(exc).__name__}). Consulte o log."


class KnowledgeSync(JobHandlerInterface):
    def __init__(self, settings, defects, glossary_factory):
        self.settings = settings
        self.defects = defects
        self.glossary_factory = glossary_factory

    async def _tests(self, mode, policy, progress):
        cfg = self.settings
        path = Path(cfg.test_case_manifest)
        index = create_test_case_index(cfg, path)
        previous = None
        if mode == "incremental":
            previous = json.loads(path.read_bytes())
            if (previous["plan_id"] != policy.plan_id or
                    previous.get("project") not in (None, cfg.azure_devops_project) or
                    previous.get("embedding_model") not in (None, cfg.embedding_model)):
                raise ValueError("Incompatible incremental test index")
        service = TestPlanSync(cfg.azure_devops_org_url, cfg.azure_devops_project,
                               cfg.azure_devops_pat, policy.plan_id, policy.suites)
        async with httpx.AsyncClient(timeout=60) as client:
            snapshot = await service.fetch(client)
        cases = snapshot["cases"]
        snapshot.update(
            project=cfg.azure_devops_project, embedding_model=cfg.embedding_model,
            products=dict(Counter(p for case in cases for p in case["products"])),
        )
        if previous:
            import chromadb
            from langchain_ollama import OllamaEmbeddings
            client = chromadb.PersistentClient(path=cfg.chroma_persist_directory)
            stored_path = Path(cfg.test_case_index)
            if stored_path.exists():
                stored = json.loads(stored_path.read_bytes())
                if (stored["synced_at"] == previous["synced_at"] and stored["cases"] == cases
                        and client.get_collection(previous["collection"]).count() == len(cases)):
                    return {"count": len(cases), "embeddings": 0}
            embeddings = OllamaEmbeddings(base_url=cfg.local_models_base_url, model=cfg.embedding_model)
            generated = index.incremental(snapshot, client, embeddings, previous, progress)
        else:
            index.rebuild(snapshot, progress=progress)
            generated = len(cases)
        service.save_snapshot(snapshot, Path(cfg.test_case_index))
        return {"count": len(cases), "embeddings": generated}

    async def _run(self, source, mode, policy, progress):
        cfg = self.settings
        if source == "requirements":
            result = await sync_requirements(cfg, cfg.azure_devops_project, mode, progress=progress)
            return {"count": result["requirements"], **result}
        if source == "tests":
            return await self._tests(mode, policy, progress)
        if source == "documents":
            return sync_documents(cfg, mode, progress)
        if source == "defects":
            projects = {name.strip().casefold() for name in cfg.azure_devops_defect_projects.split(",")}
            if cfg.azure_devops_project.casefold() not in projects:
                raise ValueError("Active project outside defect scope")
            return await sync_defects(cfg, mode, self.defects, progress)
        if source == "glossary":
            terms = await self.glossary_factory().discover(Extraction())
            return {"proposals": len(terms)}
        raise ValueError("Unknown source")

    async def execute(self, job, policy, progress):
        sources = list(policy.sources) if job.source == "all" else [job.source]
        requested = "glossary" in sources
        sources = [s for s in sources if s != "glossary"]
        if requested or policy.discover_after_sync:
            sources.append("glossary")
        results = {}
        for position, source in enumerate(sources):
            if source == "glossary" and not requested and not any("error" not in r for r in results.values()):
                break
            label = LABELS[source]
            progress(int(100 * position / len(sources)), f"{label} · consultando fontes", results)

            def batch(offset, total):
                percent = int(100 * (position + (offset / total)) / len(sources))
                progress(percent, f"{label} · indexando {offset} de {total}", results)

            try:
                result = await self._run(source, job.mode, policy, batch)
                result["checked_at"] = datetime.now(UTC).isoformat()
                results[source] = result
            except Exception as exc:
                logger.warning("Falha na tarefa %s, fonte %s: %s", job.id, source, type(exc).__name__)
                results[source] = {"error": failure_message(exc)}
            progress(int(100 * (position + 1) / len(sources)), f"{label} · finalizada", results)
        return results
