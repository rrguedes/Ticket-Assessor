"""Synchronize, index, or search existing Azure DevOps defects."""

import argparse
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from app.config import get_settings
from app.services.agent.rag.defect_index import create_defect_index
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.defect_index_sync import DefectIndexSync

load_dotenv()


async def _sync(mode: str) -> None:
    settings = get_settings()
    snapshot_path = Path(settings.defect_index_snapshot)
    manifest_path = Path(settings.defect_index_manifest)
    current_snapshot = None
    if mode == "incremental":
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

    previous_keys = {
        (item["project"], int(item["id"]))
        for item in (current_snapshot or {}).get("work_items", [])
    }
    new_count = sum(
        (item["project"], int(item["id"])) not in previous_keys
        for item in snapshot["work_items"]
    )
    if mode == "full" or new_count or not manifest_path.exists():
        index = create_defect_index(settings, manifest_path)
        manifest = await asyncio.to_thread(index.rebuild, snapshot)
        print(
            f"Indexados {manifest['count']} defeitos na coleção "
            f"{manifest['collection']}."
        )
    else:
        print("Nenhum work item novo; o índice publicado permanece inalterado.")

    sync.save_snapshot(snapshot, snapshot_path)
    print(
        f"Sincronização {mode} concluída para {len(projects)} projetos; "
        f"{new_count} work items novos."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sincronizar ou consultar o índice de bugs/defects"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("full", help="reconciliar todos os defeitos desde 2024")
    commands.add_parser(
        "incremental", help="indexar somente os novos work items desde o último marco"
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
