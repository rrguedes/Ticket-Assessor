"""Synchronize, index, or search existing Azure DevOps defects."""

import argparse
import asyncio
import json

from dotenv import load_dotenv

from app.config import get_settings
from app.database.connection import SessionLocal, engine
from app.database.models import Defect
from app.services.defect_repository import DefectRepository
from app.services.agent.rag.defect_index import create_defect_index
from app.services.defect_sync import sync_defects

load_dotenv()


async def _sync(mode: str) -> None:
    settings = get_settings()
    Defect.__table__.create(engine, checkfirst=True)
    repository = DefectRepository(SessionLocal, settings.azure_devops_org_url)
    result = await sync_defects(settings, mode, repository)
    print(json.dumps(result))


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
