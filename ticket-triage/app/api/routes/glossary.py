"""Manage project terminology and explicitly publish reviewed definitions."""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException
from langchain_core.exceptions import OutputParserException
from ollama import ResponseError
from openai import APIError
import httpx

from app.config import get_settings
from app.database.connection import SessionLocal
from app.schemas.glossary import Decision, Entry, Extraction, GlossaryPage, NewTerm
from app.services.agent.glossary_agent import GlossaryAgent, TermDiscoveryAgent
from app.services.agent.rag.glossary_source import IndexedGlossarySource
from app.services.glossary_repository import GlossaryConflict, GlossaryRepository
from app.services.glossary_service import GlossaryService

router = APIRouter(prefix="/glossary", tags=["glossary"])


def get_service() -> GlossaryService:
    settings = get_settings()
    return GlossaryService(
        GlossaryRepository(SessionLocal, settings), IndexedGlossarySource(settings), GlossaryAgent(), TermDiscoveryAgent()
    )


@router.get("")
def glossary(service: GlossaryService = Depends(get_service)) -> GlossaryPage:
    return GlossaryPage(project=get_settings().azure_devops_project, entries=service.repository.entries())


@router.post("")
def create_terms(
    terms: Annotated[list[NewTerm], Body(min_length=1, max_length=200)],
    service: GlossaryService = Depends(get_service),
) -> list[Entry]:
    try:
        return service.create(terms)
    except GlossaryConflict as exc:
        raise HTTPException(409, "Já existe um termo com esse nome no mesmo escopo.") from exc


@router.post("/discover")
async def discover(request: Extraction, service: GlossaryService = Depends(get_service)) -> list[Entry]:
    try:
        return await service.discover(request)
    except GlossaryConflict as exc:
        raise HTTPException(409, "O glossário mudou. Atualize a página.") from exc
    except (ValueError, OutputParserException, ResponseError, APIError, httpx.HTTPError, OSError) as exc:
        raise HTTPException(502, "Falha na extração. Confira os índices e o modelo.") from exc


@router.put("/{entry_id}")
def decide(entry_id: int, decision: Decision, service: GlossaryService = Depends(get_service)) -> Entry:
    try:
        item = service.decide(entry_id, decision)
    except GlossaryConflict as exc:
        raise HTTPException(409, "O termo mudou. Revise a versão atual.") from exc
    if item is None:
        raise HTTPException(404, "Termo não encontrado.")
    return item
