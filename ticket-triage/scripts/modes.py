"""Indexa os documentos de modo de operação: python -m scripts.modes --help."""

import argparse
import sys
import re
import unicodedata
from pathlib import Path

from app.services.agent.rag.document_loader import PDFDocumentLoaderRAGService


def _indexer(path: str) -> bool:
    """Prepara o processo de indexação"""
    pdf_file = Path(path)
    collection_name = _collection_name(pdf_file.name)
    print(f"\033[33mNome da Collection: {collection_name}\033[0m")
    indexer = PDFDocumentLoaderRAGService(str(pdf_file), collection_name)
    indexer.load_and_process_document()
    return True


def _collection_name(name: str) -> str:
    """Normaliza o nome da coleção"""
    nome = Path(name).stem.lower()
    nome = unicodedata.normalize("NFKD", nome)
    nome = "".join(c for c in nome if not unicodedata.combining(c))
    nome = re.sub(r"[^a-z0-9]+", "-", nome).strip("-")
    nome = nome[:59].rstrip("-") or "arquivo"
    return f"pdf-{nome}"


def _search(query: str, k: int, collection: str):
    indexer = PDFDocumentLoaderRAGService(file_path="", collection_name=collection)
    return indexer.search(query, collection=collection, k=k)


def main():
    """Ponto de entrada para o modo de operação de indexação e busca de documentos."""
    parser = argparse.ArgumentParser(
        description="Indexar os documentos de modo de operação para uso em recuperação"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index")
    index.add_argument("pdf_file")
    search = commands.add_parser("search")
    search.add_argument("-c", "--collection", help="Nome da coleção para busca")
    search.add_argument("query")
    search.add_argument("-k", type=int, default=5)
    args = parser.parse_args()
    if args.command == "index":
        if (
            Path(args.pdf_file).is_file()
            and Path(args.pdf_file).suffix.lower() == ".pdf"
        ):
            if _indexer(args.pdf_file):
                sys.exit("✅ O arquivo foi indexado com sucesso!")
            else:
                sys.exit("⚠️ Falha ao indexar o arquivo.")
        else:
            sys.exit(f"⚠️ Arquivo inválido ou inexistente: {args.pdf_file}")
    else:
        if not args.collection:
            sys.exit("⚠️ O nome da coleção é obrigatório para a busca.")
        result = _search(args.query, args.k, collection=args.collection)
        if not result:
            sys.exit("⚠️ Nenhum resultado encontrado.")
        for doc in result:
            print(f"{doc}\n")


if __name__ == "__main__":
    main()
