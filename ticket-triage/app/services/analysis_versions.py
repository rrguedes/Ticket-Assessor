"""Content versions shared by batch planning and individual evaluations."""
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import httpx

from app.i18n import language
from app.schemas.artifact import ArtifactMetadata
from app.services.agent.chat import chat_model_name
from app.services.agent.rag.document_sync import published_documents
from app.services.agent.rag.requirement_index import load_source
from app.services.agent.tokenization import local_encoder


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _key(path):
    path = Path(path)
    stat = path.stat()
    return path, stat.st_mtime_ns, stat.st_size


@lru_cache(maxsize=32)
def _snapshot(key, manifest=None):
    data = json.loads(key[0].read_bytes())
    if manifest:
        published = json.loads(manifest[0].read_bytes())
        if published["synced_at"] != data["synced_at"]:
            raise ValueError("Unpublished snapshot")
    for name in ("collection", "synced_at", "incremental_after"):
        data.pop(name, None)
    return fingerprint(data)


def _source(cfg, check):
    if check == "requirements":
        spec = load_source(cfg, cfg.azure_devops_project)
        path = Path(cfg.requirement_index_directory) / spec.key / "manifest.json"
        return fingerprint([_snapshot(_key(path)), spec.model_dump(), cfg.requirement_candidate_limit])
    if check == "documents":
        files = published_documents(cfg)
        if not files:
            return None
        return fingerprint({k: v.get("digest", v["collection"]) for k, v in files.items()})
    if check == "test_cases":
        return _snapshot(_key(cfg.test_case_index), _key(cfg.test_case_manifest))
    return _snapshot(_key(cfg.defect_index_snapshot), _key(cfg.defect_index_manifest))


def model_version(cfg):
    name = chat_model_name(cfg)
    if not cfg.use_local_models:
        return "openai:" + name
    try:
        response = httpx.get(cfg.local_models_base_url.rstrip("/") + "/api/tags", timeout=3)
        response.raise_for_status()
        for model in response.json()["models"]:
            if model["name"] in (name, name + ":latest"):
                return f"ollama:{name}@{model['digest']}"
    except (httpx.HTTPError, KeyError, ValueError):
        pass
    return None


@lru_cache(maxsize=32)
def _code(*files):
    return sha256(b"".join((Path(__file__).parent / (name + ".py")).read_bytes()
                           for name in files)).hexdigest()


AGENTS = {
    "scenarios": "agent/scenario_splitter",
    "quality": "agent/ticket_evaluator_agent",
    "requirements": "agent/requirement_coverage_analyzer",
    "test_cases": "agent/existing_test_case_analyzer",
    "existing_defects": "agent/existing_defect_analyzer",
    "documents": "agent/rag/requirements_retriever",
}


_ARTIFACT_FILES = {
    "quality": (AGENTS["quality"], "agent/ticket_summarizer_agent"),
    "test_cases": (AGENTS["test_cases"], "agent/ticket_summarizer_agent"),
    "existing_defects": (AGENTS["existing_defects"], "agent/ticket_summarizer_agent"),
    "requirements": (AGENTS["requirements"],),
    "scenarios": (AGENTS["scenarios"], AGENTS["requirements"], AGENTS["test_cases"], "scenario_service"),
    "case_proposals": ("agent/test_case_recommender", "agent/test_case_reviewer", "additional_coverage"),
    "requirement_proposals": ("agent/requirement_recommender", "agent/requirement_reviewer", "requirement_service"),
}


def artifact_metadata(kind: str, prompt_version: str | None = None) -> ArtifactMetadata:
    locale = language.get()
    code = _code("agent/output_language", *_ARTIFACT_FILES[kind])
    version = fingerprint([kind, code, locale, prompt_version])[:12]
    return ArtifactMetadata(language=locale, version=version)


def evaluation_metadata(metadata, evaluation, requirements, test_cases, defects):
    result = {"analysis_language": language.get(), **(metadata or {})}
    artifacts = {}
    for name, output in (("quality", evaluation), ("requirements", requirements),
                         ("test_cases", test_cases), ("existing_defects", defects)):
        if output is None:
            continue
        if name in result.get("reused", []):
            original = result.get("artifacts", {}).get(name)
            if original:
                artifacts[name] = original
            continue
        audit = evaluation.quality_audit if name == "quality" else None
        artifacts[name] = artifact_metadata(name, audit.prompt_version if audit else None).model_dump()
    return {**result, "artifacts": artifacts}


def context_version(cfg):
    encoding = "native"
    if getattr(cfg, "use_local_models", False):
        encoding = (cfg.local_tokenizers[cfg.local_model_name]["sha256"]
                    if local_encoder(cfg) else "bytes")
    return fingerprint([_code("agent/tokenization", "agent/context_budget", "log_compaction"), encoding])


def versions(cfg, glossary, model, checks):
    result = {}
    shared = _code("ticket_service", "glossary_service", "agent/chat", "azure_devops")
    for check in checks:
        agent_files = (AGENTS[check],) if check == "documents" else (AGENTS[check], "agent/output_language")
        deps = {"pipeline": shared, "glossary": glossary, "agent": _code(*agent_files)}
        if check != "documents":
            deps["model"] = model
            deps["context"] = context_version(cfg)
        if check in ("quality", "test_cases", "existing_defects"):
            deps.update(summary=_code("agent/ticket_summarizer_agent"),
                        images=cfg.summary_images_enabled)
        if check == "scenarios":
            sources = versions(cfg, glossary, None, ["requirements", "test_cases"])
            deps.update(logic=_code("scenario_service"),
                        terms=fingerprint(cfg.scenario_glossaries.get(cfg.azure_devops_project, {})),
                        source=fingerprint(sources) if all(d["source"] for d in sources.values()) else None)
        elif check != "quality":
            index = {"requirements": "requirement_index", "test_cases": "test_case_index",
                     "existing_defects": "defect_index", "documents": "document_sync"}[check]
            deps.update(embedding=cfg.embedding_model,
                        search=_code("agent/rag/hybrid", "agent/rag/" + index))
            try:
                deps["source"] = _source(cfg, check)
            except (OSError, ValueError, KeyError, TypeError):
                deps["source"] = None
        result[check] = deps
    return result
