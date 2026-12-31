import httpx
from app.i18n import status
from starlette.concurrency import run_in_threadpool

from app.services.agent.production_escape_analyzer import ProductionEscapeAnalyzer
from app.services.production import ProductionService, preview_production, validate_selection
from app.services.analysis_planner import AnalysisPlanner
from app.services.analysis_versions import model_version
from app.services.glossary_repository import GlossaryRepository
from fastapi import APIRouter, Depends, HTTPException

from app.config import get_settings
from app.database.connection import SessionLocal
from app.schemas.batch import Action, BatchFilters, BatchRequest, BatchTicket, BatchView, ExecutionPlan, FilterOptions
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.batch_query import BatchQuery
from app.services.batch_repository import BatchRepository
from app.services.job_repository import JobRepository, QueueConflict

router = APIRouter(prefix="/batches", tags=["batches"])


def repository():
    return BatchRepository(SessionLocal, JobRepository(SessionLocal, get_settings()).scope)


def fetcher():
    cfg = get_settings()
    return AzureDevOpsTicketFetcher(
        cfg.azure_devops_org_url, cfg.azure_devops_project, cfg.azure_devops_pat
    )


def query():
    return BatchQuery(fetcher(), get_settings().azure_devops_project)


@router.get("/options")
async def options(source: AzureDevOpsTicketFetcher = Depends(fetcher)) -> FilterOptions:
    return await source.batch_options()


@router.post("/preview")
async def preview(filters: BatchFilters, source: BatchQuery = Depends(query)) -> list[BatchTicket]:
    try:
        return await source.search(filters)
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Confira os filtros e o acesso ao Azure DevOps.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("")
def history(repo: BatchRepository = Depends(repository)) -> list[BatchView]:
    return [localized_batch(job) for job in repo.history()]


def localized_batch(job):
    view = BatchView.model_validate(job)
    results = {key: item.model_copy(update={"error": status(item.error)})
               for key, item in view.results.items()}
    return view.model_copy(update={"results": results})


def production_service():
    cfg = get_settings()
    return ProductionService(cfg, repository().scope, model_version(cfg), fetcher(), ProductionEscapeAnalyzer())


def planner():
    cfg = get_settings()
    vocabulary = GlossaryRepository(SessionLocal, cfg).vocabulary()
    return AnalysisPlanner(SessionLocal, cfg, vocabulary.version, model_version(cfg))


@router.post("/plan")
async def plan(request: BatchRequest, source: BatchQuery = Depends(query),
               analysis: AnalysisPlanner = Depends(planner)) -> list[ExecutionPlan]:
    items = await preview(BatchFilters(ids=request.ids), source)
    if {item.id for item in items} != set(request.ids):
        raise HTTPException(409, "Seleção indisponível neste projeto. Refaça a busca.")
    if request.purpose == "production":
        try:
            plans = await run_in_threadpool(preview_production, analysis, items, request)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    else:
        plans = await run_in_threadpool(analysis.preview, items, request)
    return [item.model_copy(update={"reasons": {k: status(v) for k, v in item.reasons.items()}})
            for item in plans]


@router.post("", status_code=202)
async def enqueue(request: BatchRequest, repo: BatchRepository = Depends(repository),
                  source: BatchQuery = Depends(query)) -> BatchView:
    items = await preview(BatchFilters(ids=request.ids), source)
    if {item.id for item in items} != set(request.ids):
        raise HTTPException(409, "Seleção indisponível neste projeto. Refaça a busca.")
    if request.purpose == "production":
        try:
            validate_selection(get_settings(), items)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    return repo.enqueue(request)


@router.post("/{job_id}/{action}")
def control(job_id: int, action: Action, repo: BatchRepository = Depends(repository)) -> BatchView:
    try:
        return localized_batch(repo.control(job_id, action))
    except QueueConflict as exc:
        raise HTTPException(409, str(exc)) from exc
