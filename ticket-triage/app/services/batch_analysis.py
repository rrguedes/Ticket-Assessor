import asyncio
import logging

from app.i18n import language
from app.services.analysis_planner import SkipEvaluation
from app.services.batch_repository import BatchRepository
from app.services.interfaces import BatchProcessorInterface

logger = logging.getLogger(__name__)


class BatchAnalysis(BatchProcessorInterface):
    def __init__(self, repository: BatchRepository, service_factory, production_factory=None):
        self.production_factory = production_factory
        self.repository = repository
        self.service_factory = service_factory

    def process_next(self) -> None:
        claim = self.repository.claim()
        if not claim:
            return
        with self.repository.sessions() as db:
            token = language.set(claim.analysis_language or "pt-BR")
            try:
                if claim.payload.purpose == "production":
                    result = asyncio.run(self.production_factory().audit(db, claim.stage, claim.payload.mode))
                else:
                    result = self._evaluate(db, claim)
            except SkipEvaluation:
                result = {"skipped": True}
            except Exception as exc:
                db.rollback()
                logger.warning("Lote %s, ticket %s: %s", claim.id, claim.stage, type(exc).__name__)
                result = {"error": "Falha ao avaliar o ticket."}
            finally:
                language.reset(token)
            # Commit the evaluation and its checkpoint together.
            self.repository.complete(db, claim, result)
            db.commit()

    def _evaluate(self, db, claim):
        service = self.service_factory(db)
        saved = asyncio.run(service.evaluate_ticket(
            claim.stage, mode=claim.payload.mode, **claim.payload.checks.model_dump()
        ))
        project = (saved.original_ticket.project or "") if saved.original_ticket else ""
        if (saved.ticket_id != claim.stage or
                project.casefold() != self.repository.scope.rsplit("/", 1)[-1]):
            raise ValueError("Ticket fora do escopo do lote.")
        retryable = (getattr(saved, "analysis_metadata", None) or {}).get("retryable", [])
        retryable = [key for key in retryable if key in ["quality", *(saved.requested_checks or [])]]
        result = {"evaluation_id": saved.id, "retryable": retryable,
                  "reused": getattr(service, "reused_evaluation", False) is True}
        if retryable:
            result["error"] = "Análise técnica incompleta."
        return result
