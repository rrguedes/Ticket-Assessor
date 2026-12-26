"""Run with python -m scripts.sync_requirements --project rumo --mode full."""

import argparse
import asyncio
import json

from app.config import get_settings
from app.services.agent.rag.requirement_index import create_requirement_index, load_source
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.requirement_index_sync import RequirementIndexSync


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--mode", required=True, choices=["full", "incremental"])
    parser.add_argument("--confirm-removals", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    source = load_source(settings, args.project)
    client = AzureDevOpsTicketFetcher(
        settings.azure_devops_org_url, source.project, settings.azure_devops_pat
    )
    index = create_requirement_index(settings, source)
    previous = None
    if args.mode == "incremental":
        if not index.path.exists():
            parser.error("Run a full sync first")
        previous = index.current()
    old = json.loads(index.path.read_bytes())["records"] if index.path.exists() else {}
    sync = RequirementIndexSync(client, source)
    records = await sync.sync(old if previous else None)
    removed = old.keys() - records.keys()
    if removed and not args.confirm_removals:
        parser.error(f"Check scope and permissions for {sorted(removed)} before --confirm-removals")
    if not records and not old:
        parser.error("No requirements found. Check product roots and work item types.")
    updated = sum(records[k] != old[k] for k in old.keys() & records.keys())
    generated = 0
    if not previous or old != records:
        generated = index.publish(records, previous)
    print(json.dumps({
        "project": source.project, "mode": args.mode, "requirements": len(records),
        "skipped": sync.skipped,
        "products": len({r["product_id"] for r in records.values()}),
        "new": len(records.keys() - old.keys()), "removed": len(removed),
        "updated": updated, "unchanged": len(old.keys() & records.keys()) - updated,
        "embeddings": generated,
    }))


if __name__ == "__main__":
    asyncio.run(main())
