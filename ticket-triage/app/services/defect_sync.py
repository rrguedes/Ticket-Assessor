"""Shared defect synchronization for the command line and background jobs."""

import asyncio
import json
from pathlib import Path

from app.services.agent.rag.defect_index import create_defect_index
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.defect_index_sync import DefectIndexSync


async def sync_defects(settings, mode: str, repository, progress=None) -> dict:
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
        if mode == "incremental" and (
            current_snapshot["projects"] != projects
            or current_snapshot["area_path"] != settings.defect_area_path
            or current_snapshot["iteration_path"] != settings.defect_iteration_path
            or current_snapshot["start_date"] != settings.defect_start_date
        ):
            raise ValueError("Defect scope changed. Run full sync")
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

    if not snapshot["work_items"]:
        raise ValueError("Empty defect snapshot")
    repository.save_batch(grouped, reconcile=mode == "full")
    result = {"count": len(snapshot["work_items"]), "changed": changed}
    if mode == "import":
        return result
    if mode in {"full", "rebuild"} or changed or not manifest_path.exists():
        index = create_defect_index(settings, manifest_path)
        await asyncio.to_thread(index.rebuild, snapshot, progress=progress)
    if mode in {"full", "incremental"}:
        sync.save_snapshot(snapshot, snapshot_path)
    return result
