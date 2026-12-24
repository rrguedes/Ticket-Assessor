"""Synchronize, index, or search existing Azure DevOps defects."""

import argparse
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from app.config import get_settings
from app.database.connection import SessionLocal, engine
from app.database.models import Defect
from app.services.defect_repository import DefectRepository
from app.services.agent.rag.defect_index import create_defect_index
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.defect_index_sync import DefectIndexSync

load_dotenv()


async def _sync(mode: str) -> None:
    settings = get_settings()
    snapshot_path = Path(settings.defect_index_snapshot)
    manifest_path = Path(settings.defect_index_manifest)
    current_snapshot = None
    if mode in {"incremental", "import", "rebuild"}:
        if not snapshot_path.exists():
            raise FileNotFoundError(
                f"Defect snapshot not found at {snapshot_path}; run the full sync first"
            )
        with snapshot_path.open(encoding="utf-8") as file:
            current_snapshot = json.load(file)

    projects = [
        project.strip()
        for project in settings.azure_devops_defect_projects.split(",")
        if project.strip()
    ]
    if mode in {"import", "rebuild"}:
        snapshot = current_snapshot
    else:
        fetcher = AzureDevOpsTicketFetcher(
            org_url=settings.azure_devops_org_url,
            project=settings.azure_devops_project,
            pat=settings.azure_devops_pat,
        )
        sync = DefectIndexSync(
            fetcher=fetcher,
            projects=projects,
            area_path=settings.defect_area_path,
            iteration_path=settings.defect_iteration_path,
            start_date=settings.defect_start_date,
        )
        snapshot = await sync.sync(mode, current_snapshot)

    grouped = {project: [] for project in snapshot["projects"]}
    previous = {
        (item["project"], item["id"]): item
        for item in (current_snapshot or {}).get("work_items", [])
    }
    changed = 0
    for item in snapshot["work_items"]:
        if mode == "incremental" and previous.get((item["project"], item["id"])) == item:
            continue
        grouped[item["project"]].append(AzureDevOpsTicketFetcher.to_ticket_data(item))
        changed += 1

    Defect.__table__.create(engine, checkfirst=True)
    repository = DefectRepository(SessionLocal, settings.azure_devops_org_url)
    repository.save_batch(grouped, reconcile=mode == "full")
    print(f"PostgreSQL: {changed} registros processados.")
    if mode == "import":
        return
    if mode in {"full", "rebuild"} or changed or not manifest_path.exists():
        index = create_defect_index(settings, manifest_path)
        manifest = await asyncio.to_thread(index.rebuild, snapshot)
        print(
            f"Indexados {manifest['count']} defeitos na coleção "
            f"{manifest['collection']}."
        )
    else:
        print("Sem alterações no índice.")
    if mode in {"full", "incremental"}:
        sync.save_snapshot(snapshot, snapshot_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sincronizar ou consultar o índice de bugs/defects"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import", help="carregar o snapshot no PostgreSQL sem consultar APIs")
    commands.add_parser("rebuild", help="reprocessar o snapshot no PostgreSQL e no Chroma")
    commands.add_parser("full", help="reconciliar todos os defeitos desde 2024")
    commands.add_parser(
        "incremental", help="sincronizar itens novos e modificados"
    )
    search = commands.add_parser("search", help="consultar defeitos indexados")
    search.add_argument("query")
    search.add_argument("-k", type=int, default=5)
    args = parser.parse_args()

    if args.command == "search":
        settings = get_settings()
        index = create_defect_index(settings, settings.defect_index_manifest)
        result = index.search(args.query, args.k)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    asyncio.run(_sync(args.command))


if __name__ == "__main__":
    main()
