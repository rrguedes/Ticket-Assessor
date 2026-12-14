"""Synchronize filtered Azure DevOps defects for full or incremental indexing."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from app.services.azure_devops import AzureDevOpsTicketFetcher


class DefectIndexSync:
    def __init__(
        self,
        fetcher: AzureDevOpsTicketFetcher,
        projects: list[str],
        area_path: str,
        iteration_path: str,
        start_date: str = "2024-01-01",
    ) -> None:
        if not projects or len(set(projects)) != len(projects):
            raise ValueError("projects must contain unique project names")
        self._fetcher = fetcher
        self._projects = projects
        self._area_path = area_path
        self._iteration_path = iteration_path
        self._start_date = start_date

    async def sync(self, mode: str, current_snapshot: dict | None = None) -> dict:
        if mode not in {"full", "incremental"}:
            raise ValueError("mode must be 'full' or 'incremental'")
        if mode == "incremental" and current_snapshot is None:
            raise ValueError("Run a full defect sync before incremental sync")

        started_at = datetime.now(timezone.utc).isoformat()
        existing_items = (
            current_snapshot.get("work_items", []) if current_snapshot else []
        )
        indexed_keys = {
            (str(item["project"]), int(item["id"])) for item in existing_items
        }
        work_items = list(existing_items) if mode == "incremental" else []
        incremental_after = (
            dict(current_snapshot.get("incremental_after", {}))
            if current_snapshot
            else {}
        )

        for project in self._projects:
            since = self._start_date
            if mode == "incremental":
                since = incremental_after.get(project)
                if not since:
                    raise ValueError(
                        f"Missing incremental checkpoint for project {project}; "
                        "run a full defect sync"
                    )

            where_clause = self._build_where_clause(project, since)
            work_item_ids = await self._fetcher.query_work_item_ids(
                project, where_clause
            )
            if mode == "incremental":
                work_item_ids = [
                    item_id
                    for item_id in work_item_ids
                    if (project, item_id) not in indexed_keys
                ]
            if not work_item_ids:
                incremental_after[project] = started_at
                continue

            fetched = await self._fetcher.fetch_work_items(project, work_item_ids)
            for item in fetched:
                item["project"] = project
                key = (project, int(item["id"]))
                if mode == "incremental" and key in indexed_keys:
                    continue
                work_items.append(item)
                indexed_keys.add(key)
            incremental_after[project] = started_at

        work_items.sort(
            key=lambda item: (
                str(item.get("project", "")),
                str(item.get("fields", {}).get("System.CreatedDate", "")),
                int(item["id"]),
            )
        )
        return {
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "projects": self._projects,
            "area_path": self._area_path,
            "iteration_path": self._iteration_path,
            "start_date": self._start_date,
            "incremental_after": incremental_after,
            "work_items": work_items,
        }

    def _build_where_clause(self, project: str, since: str) -> str:
        def wiql_string(value: str) -> str:
            return "'" + value.replace("'", "''") + "'"

        return " AND ".join(
            [
                f"[System.TeamProject] = {wiql_string(project)}",
                "[System.WorkItemType] IN ('Bug', 'Defect')",
                f"[System.AreaPath] = {wiql_string(self._area_path)}",
                f"[System.IterationPath] = {wiql_string(self._iteration_path)}",
                f"[System.CreatedDate] >= {wiql_string(since)}",
            ]
        )

    @staticmethod
    def save_snapshot(snapshot: dict, destination: str | Path) -> None:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        filename = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, delete=False
            ) as file:
                filename = file.name
                json.dump(snapshot, file, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(filename, path)
        finally:
            if filename and os.path.exists(filename):
                os.unlink(filename)
