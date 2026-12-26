"""Run with python -m scripts.sync_requirements --project rumo --mode full."""

import argparse
import asyncio
import json

from app.config import get_settings
from app.services.requirement_sync import sync_requirements


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--mode", required=True, choices=["full", "incremental"])
    parser.add_argument("--confirm-removals", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    try:
        result = await sync_requirements(settings, args.project, args.mode, args.confirm_removals)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result))


if __name__ == "__main__":
    asyncio.run(main())
