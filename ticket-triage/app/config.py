"""
Application configuration — centralises all environment variables.
Single Responsibility: Only manages settings and their defaults.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    openai_api_key: str
    azure_devops_pat: str
    azure_devops_org_url: str
    azure_devops_project: str
    openai_model: str = "llama3.2"
    use_local_models: bool
    local_models_base_url: str
    local_model_name: str
    local_tokenizers: dict[str, dict[str, str]] = {
        "qwen3.5:4b": {
            "path": "app/tokenizers/qwen3.5-4b.json",
            "sha256": "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42",
        },
    }
    debug_mode: bool = False
    summary_images_enabled: bool = False
    embedding_model: str = "text-embedding-3-large"
    chroma_persist_directory: str = "chroma_db"
    requirement_sources: str = "app/requirement_sources.json"
    requirement_index_directory: str = "app/vector_store/requirements"
    glossary_pdf_collections: dict[str, list[str]] = {
        "RUMO": ["pdf-modos-de-operacao-cbl", "pdf-modos-de-operacao-twc"]
    }
    production_fields: dict[str, str] = {"RUMO": "Custom.ExistsinProductionBuild"}
    production_modes: dict[str, list[str]] = {"RUMO": ["CBL", "TWC", "IVOC"]}
    production_types: dict[str, list[str]] = {"RUMO": ["Bug", "Defect"]}
    production_mode_fields: dict[str, str] = {}
    gap_priorities: dict[str, str] = {"both": "Alta", "single": "Média", "partial": "Baixa"}
    scenario_glossaries: dict[str, dict[str, str]] = {}
    requirement_candidate_limit: int = 10
    knowledge_pdf_directory: str = "app/vector_store"
    test_case_manifest: str = "app/vector_store/test_cases/manifest.json"
    test_case_index: str = "sample_index.json"
    azure_devops_defect_projects: str = "RUMO"
    defect_area_path: str = r"RUMO\RUMO-MVP\IVOC Stabilization TWC"
    defect_iteration_path: str = r"RUMO\RUMO-MVP\IVOC Stabilization TWC"
    defect_start_date: str = "2024-01-01"
    defect_index_manifest: str = "app/vector_store/defects/manifest.json"
    defect_index_snapshot: str = "app/vector_store/defects/work_items.json"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance (avoids re-parsing env on every request)."""
    return Settings()
