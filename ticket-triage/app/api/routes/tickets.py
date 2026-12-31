"""
Ticket API routes.
Single Responsibility: only maps HTTP requests to service calls and formats responses.
"""

from __future__ import annotations

import json
import logging
from typing import Literal
from contextlib import aclosing

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from app import i18n
from fastapi.responses import StreamingResponse
from langchain_core.exceptions import OutputParserException
from ollama import ResponseError
from openai import APIError
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.database.connection import SessionLocal, get_db
from app.schemas.scenario import ScenarioData, ScenarioReport, ScenarioReview
from app.services.agent.scenario_splitter import ScenarioSplitter
from app.services.glossary_repository import GlossaryRepository
from app.services.scenario_service import ScenarioService
from app.services.scenario_benchmark import benchmark
from app.schemas.test_design import ReviewedProposals
from app.schemas.requirement_design import RequirementReport
from app.services.agent.requirement_recommender import RequirementRecommender
from app.services.agent.requirement_reviewer import RequirementReviewer
from app.services.requirement_service import RequirementService
from app.schemas.ticket import (
    EvaluateTicketRequest,
    EvaluationListResponse,
    EvaluationResponse,
    EvidenceEntry,
    TicketSuggestion,
    WorkspaceOverview,
)
from app.services.additional_coverage import AdditionalCoverageService
from app.services.agent.chat import chat_model_name
from app.services.agent.test_case_recommender import TestCaseRecommender
from app.services.agent.test_case_reviewer import TestCaseReviewer
from app.services.agent.existing_defect_analyzer import ExistingDefectAnalyzer
from app.services.agent.existing_test_case_analyzer import ExistingTestCaseAnalyzer
from app.services.agent.context_budget import ContextBudgetError
from app.services.agent.rag.requirement_index import WorkItemRequirementRetriever
from app.services.agent.requirement_coverage_analyzer import RequirementCoverageAnalyzer
from app.services.agent.rag.document_sync import published_documents
from app.services.agent.rag.requirements_retriever import RequirementsRetriever
from app.services.agent.ticket_evaluator_agent import InconsistentEvaluationError, TicketEvaluatorAgent
from app.services.agent.ticket_summarizer_agent import TicketSummarizerAgent
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.analysis_planner import AnalysisPlanner
from app.services.analysis_versions import model_version
from app.services.defect_repository import CachedTicketFetcher, DefectRepository
from app.services.defect_retriever import DefectIndexNotReadyError, DefectRetriever
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.test_case_retriever import TestCaseRetriever
from app.services.ticket_service import TicketTriageService
from app.services.workspace_reader import WorkspaceReader

router = APIRouter(prefix="/tickets", tags=["tickets"])
logger = logging.getLogger(__name__)
# Full paths: /triage/tickets/evaluate, /triage/tickets/evaluations, …


# ── Dependency factory ────────────────────────────────────────────────────────


def _get_service(db: Session = Depends(get_db)) -> TicketTriageService:
    return build_service(db)


def build_service(db: Session, *, batch: bool = False) -> TicketTriageService:
    cfg = get_settings()
    vocabulary = GlossaryRepository(SessionLocal, cfg).vocabulary()
    source = AzureDevOpsTicketFetcher(
        org_url=cfg.azure_devops_org_url,
        project=cfg.azure_devops_project,
        pat=cfg.azure_devops_pat,
        include_images=cfg.summary_images_enabled,
    )
    documents = published_documents(cfg)
    model = model_version(cfg)
    return TicketTriageService(
        ticket_fetcher=source if batch or cfg.summary_images_enabled else CachedTicketFetcher(
            source=source,
            repository=DefectRepository(SessionLocal, cfg.azure_devops_org_url),
            project=cfg.azure_devops_project,
            refresh=True,
        ),
        scenarios=_get_scenario_service() if batch else None,
        planner=AnalysisPlanner(SessionLocal, cfg, vocabulary.version, model),
        ai_evaluator=TicketEvaluatorAgent(),
        vocabulary=vocabulary,
        summarizer=TicketSummarizerAgent(sessions=SessionLocal, vocabulary=vocabulary, model_version=model),
        evaluation_repo=PostgreSQLEvaluationRepository(db=db, commit_evaluation=not batch),
        requirement_search=WorkItemRequirementRetriever(cfg),
        requirement_analyzer=RequirementCoverageAnalyzer(),
        requirements_retriever=RequirementsRetriever(tuple(documents), published=documents),
        test_case_retriever=TestCaseRetriever(
            settings=cfg,
            manifest_path=cfg.test_case_manifest,
        ),
        defect_retriever=DefectRetriever(
            settings=cfg,
            manifest_path=cfg.defect_index_manifest,
        ),
        defect_analyzer=ExistingDefectAnalyzer(),
        test_case_analyzer=ExistingTestCaseAnalyzer(),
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
            **({"mode": "incremental"} if form.incremental else {}),
            check_requirements=form.check_requirements,
            check_documents=form.check_documents,
            check_test_cases=form.check_test_cases,
            check_existing_defects=form.check_existing_defects,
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
    except DefectIndexNotReadyError:
        raise HTTPException(
            status_code=503,
            detail=(
                "Índice de defeitos não encontrado. Execute uma sincronização "
                "completa antes de consultar defeitos existentes."
            ),
        )
    except ContextBudgetError as exc:
        raise HTTPException(422, str(exc)) from exc
    except InconsistentEvaluationError as exc:
        raise HTTPException(502, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))


@router.post(
    "/evaluate/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/x-ndjson": {}}}},
)
async def stream_ticket_evaluation(form: EvaluateTicketRequest) -> StreamingResponse:
    """Stream status, feedback previews, and the saved ticket evaluation."""

    async def events():
        try:
            # FastAPI 0.115 closes yield dependencies before streaming the body.
            with SessionLocal() as db:
                service = await run_in_threadpool(_get_service, db)
                evaluation = service.stream_evaluation(
                    form.ticket_id,
                    **({"mode": "incremental"} if form.incremental else {}),
                    check_requirements=form.check_requirements,
                    check_documents=form.check_documents,
                    check_test_cases=form.check_test_cases,
                    check_existing_defects=form.check_existing_defects,
                )
                async with aclosing(evaluation):
                    async for event_type, payload in evaluation:
                        data = (
                            payload.model_dump(mode="json")
                            if isinstance(payload, EvaluationResponse)
                            else payload
                        )
                        if event_type == "status":
                            data = i18n.status(data)
                        yield json.dumps({"type": event_type, "data": data}) + "\n"
        except Exception as exc:
            logger.exception("Ticket evaluation stream failed")
            if isinstance(exc, (InconsistentEvaluationError, ContextBudgetError)):
                message = str(exc)
            elif isinstance(exc, DefectIndexNotReadyError):
                message = (
                    "Índice de defeitos não encontrado. Execute uma sincronização "
                    "completa antes de consultar defeitos existentes."
                )
            elif isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 404:
                message = f"Ticket #{form.ticket_id} não encontrado no Azure DevOps."
            else:
                message = "Não foi possível concluir a avaliação. Tente novamente."
            code, detail = i18n.error(message)
            yield json.dumps({"type": "error", "code": code, "data": detail}) + "\n"

    body = events()
    return StreamingResponse(
        body,
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        background=BackgroundTask(body.aclose),
    )


def _get_scenario_service() -> ScenarioService:
    cfg = get_settings()
    vocabulary = GlossaryRepository(SessionLocal, cfg).vocabulary()
    return ScenarioService(
        ScenarioSplitter(vocabulary), WorkItemRequirementRetriever(cfg, hybrid=True),
        TestCaseRetriever(cfg, cfg.test_case_manifest, hybrid=True),
        RequirementCoverageAnalyzer(), ExistingTestCaseAnalyzer(),
        AzureDevOpsTicketFetcher(cfg.azure_devops_org_url, cfg.azure_devops_project, cfg.azure_devops_pat),
        cfg.azure_devops_project, chat_model_name(cfg), cfg.embedding_model, vocabulary=vocabulary,
    )


@router.get("/evaluations/{evaluation_id}/scenarios")
def read_scenarios(evaluation_id: int, db: Session = Depends(get_db)) -> ScenarioData:
    row = PostgreSQLEvaluationRepository(db).scenario_data(evaluation_id)
    if row is None:
        raise HTTPException(404, "Avaliação não encontrada.")
    return ScenarioData(report=row[0], reviews=row[1])


@router.post("/evaluations/{evaluation_id}/scenarios")
async def analyze_scenarios(
    evaluation_id: int, service: ScenarioService = Depends(_get_scenario_service),
    db: Session = Depends(get_db),
) -> ScenarioReport:
    repo = PostgreSQLEvaluationRepository(db)
    row = await run_in_threadpool(repo.scenario_data, evaluation_id)
    if row is None:
        raise HTTPException(404, "Avaliação não encontrada.")
    if row[0]:
        return ScenarioReport.model_validate(row[0])
    evaluation = await run_in_threadpool(repo.get_evaluation, evaluation_id)
    await run_in_threadpool(db.rollback)
    try:
        report = await service.analyze(evaluation)
    except ContextBudgetError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, OutputParserException, ResponseError, APIError, httpx.HTTPError, OSError) as exc:
        logger.warning("Scenario analysis failed: %s", type(exc).__name__)
        raise HTTPException(502, "Não foi possível analisar os cenários. Verifique o ticket e os índices.") from exc
    saved = await run_in_threadpool(repo.save_scenarios, evaluation_id, report.model_dump(mode="json"))
    return ScenarioReport.model_validate(saved)


@router.put("/evaluations/{evaluation_id}/scenarios/{position}/review")
def review_scenario(
    evaluation_id: int, position: int, review: ScenarioReview, db: Session = Depends(get_db),
) -> ScenarioReview:
    repo = PostgreSQLEvaluationRepository(db)
    if not repo.review_scenario(evaluation_id, position, review.model_dump(mode="json")):
        raise HTTPException(404, "Cenário não encontrado.")
    return review


@router.get("/scenario-benchmark")
def scenario_benchmark(db: Session = Depends(get_db)) -> list[dict]:
    rows = PostgreSQLEvaluationRepository(db).reviewed_scenarios()
    return benchmark(rows, get_settings().azure_devops_project)


def _get_requirement_service(db: Session = Depends(get_db)) -> RequirementService:
    return RequirementService(
        PostgreSQLEvaluationRepository(db), RequirementRecommender(), RequirementReviewer(),
        vocabulary=GlossaryRepository(SessionLocal, get_settings()).vocabulary(),
    )


@router.post("/evaluations/{evaluation_id}/requirement-proposals")
async def propose_requirements(
    evaluation_id: int,
    service: RequirementService = Depends(_get_requirement_service),
) -> RequirementReport:
    try:
        result = await service.recommend(evaluation_id)
    except ContextBudgetError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, OutputParserException, ResponseError, APIError, httpx.RequestError) as exc:
        logger.warning("Falha ao propor requisitos: %s", type(exc).__name__)
        raise HTTPException(502, "Falha ao gerar ou revisar requisitos.") from exc
    if result is None:
        raise HTTPException(404, "Avaliação não encontrada.")
    return result


def _get_coverage_service(db: Session = Depends(get_db)) -> AdditionalCoverageService:
    return AdditionalCoverageService(
        PostgreSQLEvaluationRepository(db), TestCaseRecommender(), TestCaseReviewer(),
        vocabulary=GlossaryRepository(SessionLocal, get_settings()).vocabulary(),
    )


@router.post("/evaluations/{evaluation_id}/test-case-proposals")
async def propose_test_cases(
    evaluation_id: int,
    service: AdditionalCoverageService = Depends(_get_coverage_service),
) -> ReviewedProposals:
    try:
        result = await service.recommend(evaluation_id)
    except ContextBudgetError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, OutputParserException, ResponseError, APIError, httpx.RequestError) as exc:
        logger.warning("Falha ao propor casos de teste: %s", type(exc).__name__)
        raise HTTPException(502, "Falha ao gerar ou revisar casos de teste.") from exc
    if result is None:
        raise HTTPException(404, "Avaliação não encontrada.")
    return result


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


def _get_reader(db: Session = Depends(get_db)) -> WorkspaceReader:
    cfg = get_settings()
    return WorkspaceReader(db, cfg.azure_devops_org_url, cfg.azure_devops_project)


@router.get("/overview", response_model=WorkspaceOverview)
def overview(reader: WorkspaceReader = Depends(_get_reader)):
    return {**reader.overview(), "model_name": chat_model_name(get_settings())}


@router.get("/suggestions", response_model=list[TicketSuggestion])
def ticket_suggestions(reader: WorkspaceReader = Depends(_get_reader)):
    return reader.ticket_suggestions()


@router.get("/evidence/{kind}", response_model=list[EvidenceEntry])
def evidence(
    kind: Literal["defects", "tests", "requirements"],
    q: str = "",
    offset: int = Query(0, ge=0),
    reader: WorkspaceReader = Depends(_get_reader),
):
    return reader.evidence(kind, q.strip(), offset)
