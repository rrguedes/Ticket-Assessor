"""Publish a checked full or incremental requirement snapshot."""

import json

from app.services.agent.rag.requirement_index import create_requirement_index, load_source
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.requirement_index_sync import RequirementIndexSync


async def sync_requirements(settings, project, mode, confirm_removals=False, progress=None):
    source = load_source(settings, project)
    client = AzureDevOpsTicketFetcher(
        settings.azure_devops_org_url, source.project, settings.azure_devops_pat
    )
    index = create_requirement_index(settings, source)
    previous = None
    if mode == "incremental":
        if not index.path.exists():
            raise ValueError("Run a full sync first")
        previous = index.current()
    old = previous["records"] if previous else (json.loads(index.path.read_bytes())["records"] if index.path.exists() else {})
    sync = RequirementIndexSync(client, source)
    records = await sync.sync(old if previous else None)
    removed = old.keys() - records.keys()
    if previous and old == records:
        collection = index.client.get_collection(previous["collection"])
        expected = previous.get("chunk_count")
        actual = collection.count()
        if (expected is not None and actual != expected) or actual < len(records):
            raise ValueError("Incomplete index. Run full sync")
    if removed and not confirm_removals:
        raise ValueError(f"Check scope and permissions for {sorted(removed)} before --confirm-removals")
    if not records and not old:
        raise ValueError("No requirements found. Check product roots and work item types.")
    updated = sum(records[k] != old[k] for k in old.keys() & records.keys())
    generated = 0
    if not previous or old != records:
        generated = index.publish(records, previous, progress=progress)
    return {
        "project": source.project, "mode": mode, "requirements": len(records),
        "skipped": sync.skipped,
        "products": len({r["product_id"] for r in records.values()}),
        "new": len(records.keys() - old.keys()), "removed": len(removed),
        "updated": updated, "unchanged": len(old.keys() & records.keys()) - updated,
        "embeddings": generated,
    }
