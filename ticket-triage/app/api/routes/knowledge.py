"""Compose the job worker and expose project-scoped administrative operations."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.routes import batches, tickets
from app.services.batch_analysis import BatchAnalysis
from app.config import get_settings
from app.i18n import status
from app.database.connection import SessionLocal
from app.schemas.knowledge import JobView, KnowledgeOverview, KnowledgePolicy, SyncRequest
from app.services.defect_repository import DefectRepository
from app.services.glossary_repository import GlossaryRepository
from app.services.job_repository import JobRepository, QueueConflict
from app.services.job_worker import JobWorker
from app.services.knowledge_overview import KnowledgeReader
from app.services.knowledge_sync import KnowledgeSync
from app.api.routes.glossary import get_service as glossary_factory

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def get_jobs():
    return JobRepository(SessionLocal, get_settings())


def build_worker():
    cfg = get_settings()
    return JobWorker(get_jobs(), KnowledgeSync(
        cfg, DefectRepository(SessionLocal, cfg.azure_devops_org_url), glossary_factory
    ), BatchAnalysis(batches.repository(), lambda db: tickets.build_service(db, batch=True),
                     batches.production_service))


@router.get("")
def overview(jobs: JobRepository = Depends(get_jobs)) -> KnowledgeOverview:
    cfg = get_settings()
    result = KnowledgeReader(cfg, jobs, GlossaryRepository(SessionLocal, cfg)).read()
    for source in result.sources:
        if source.source != "defects" or source.status != "ready":
            source.detail = status(source.detail)
    return result


@router.put("/settings")
def configure(policy: KnowledgePolicy, jobs: JobRepository = Depends(get_jobs)) -> KnowledgePolicy:
    jobs.configure(policy)
    return policy


@router.get("/jobs")
def history(jobs: JobRepository = Depends(get_jobs)) -> list[JobView]:
    return [localized_job(job) for job in jobs.history()]


def localized_job(job):
    results = {key: {**item, "error": status(item["error"])} if item.get("error") else item
               for key, item in job.results.items()}
    return job.model_copy(update={"stage": status(job.stage), "error": status(job.error), "results": results})


@router.post("/jobs", status_code=202)
def enqueue(request: SyncRequest, jobs: JobRepository = Depends(get_jobs)) -> JobView:
    try:
        return localized_job(jobs.enqueue(request))
    except QueueConflict as exc:
        raise HTTPException(409, str(exc)) from exc


@router.delete("/jobs/{job_id}", status_code=204)
def cancel(job_id: int, jobs: JobRepository = Depends(get_jobs)):
    if not jobs.cancel(job_id):
        raise HTTPException(409, "Somente tarefas na fila podem ser canceladas.")
