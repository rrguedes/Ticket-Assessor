"""
Ticket API routes.
Single Responsibility: only maps HTTP requests to service calls and formats responses.
"""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.connection import get_db
from app.schemas.ticket import (
    EvaluateTicketRequest,
    EvaluationListResponse,
    EvaluationResponse,
)
from app.services.agent.rag.requirements_retriever import RequirementsRetriever
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.agent.ticket_evaluator_agent import TicketEvaluatorAgent
from app.services.agent.ticket_summarizer_agent import TicketSummarizerAgent
from app.services.test_case_retriever import TestCaseRetriever
from app.services.ticket_service import TicketTriageService

router = APIRouter(prefix="/tickets", tags=["tickets"])
# Full paths: /triage/tickets/evaluate, /triage/tickets/evaluations, …


# ── Dependency factory ────────────────────────────────────────────────────────


def _get_service(db: Session = Depends(get_db)) -> TicketTriageService:
    """Compose the service with its concrete dependencies (DI via FastAPI)."""
    cfg = get_settings()
    return TicketTriageService(
        ticket_fetcher=AzureDevOpsTicketFetcher(
            org_url=cfg.azure_devops_org_url,
            project=cfg.azure_devops_project,
            pat=cfg.azure_devops_pat,
        ),
        ai_evaluator=TicketEvaluatorAgent(),
        summarizer=TicketSummarizerAgent(),
        evaluation_repo=PostgreSQLEvaluationRepository(db=db),
        requirements_retriever=RequirementsRetriever(),
        test_case_retriever=TestCaseRetriever(
            settings=cfg,
            manifest_path=cfg.test_case_manifest,
        ),
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.post("/evaluate", response_model=EvaluationResponse, status_code=200)
async def evaluate_ticket(
    form: EvaluateTicketRequest,
    service: TicketTriageService = Depends(_get_service),
) -> EvaluationResponse:
    """Fetch an Azure DevOps ticket by ID, evaluate it with AI, and persist the result."""
    try:
        return await service.evaluate_ticket(
            form.ticket_id,
            check_documents=form.check_documents,
            check_test_cases=form.check_test_cases,
        )
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail=f"Ticket #{form.ticket_id} not found in Azure DevOps.",
            )
        raise HTTPException(
            status_code=502,
            detail=f"Azure DevOps returned an error: {exc.response.status_code}.",
        )
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not reach Azure DevOps: {exc}",
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/evaluations", response_model=EvaluationListResponse)
def list_evaluations(
    limit: int = 20,
    offset: int = 0,
    service: TicketTriageService = Depends(_get_service),
) -> EvaluationListResponse:
    """Return a paginated list of all stored evaluations."""
    evaluations, total = service.get_all_evaluations(limit=limit, offset=offset)
    return EvaluationListResponse(evaluations=evaluations, total=total)


@router.get("/evaluations/{ticket_id}", response_model=list[EvaluationResponse])
def get_ticket_evaluations(
    ticket_id: str,
    service: TicketTriageService = Depends(_get_service),
) -> list[EvaluationResponse]:
    """Return all evaluations ever produced for a specific ticket ID."""
    return service.get_evaluations_by_ticket(ticket_id)
