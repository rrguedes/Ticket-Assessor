import asyncio
import logging

from app.services.batch_repository import BatchRepository
from app.services.interfaces import BatchProcessorInterface

logger = logging.getLogger(__name__)


class BatchAnalysis(BatchProcessorInterface):
    def __init__(self, repository: BatchRepository, service_factory):
        self.repository = repository
        self.service_factory = service_factory

    def process_next(self) -> None:
        claim = self.repository.claim()
        if not claim:
            return
        with self.repository.sessions() as db:
            try:
                service = self.service_factory(db)
                saved = asyncio.run(service.evaluate_ticket(
                    claim.stage, **claim.payload.checks.model_dump()
                ))
                project = (saved.original_ticket.project or "") if saved.original_ticket else ""
                if (saved.ticket_id != claim.stage or
                        project.casefold() != self.repository.scope.rsplit("/", 1)[-1]):
                    raise ValueError("Ticket fora do escopo do lote.")
                result = {"evaluation_id": saved.id}
            except Exception as exc:
                db.rollback()
                logger.warning("Lote %s, ticket %s: %s", claim.id, claim.stage, type(exc).__name__)
                result = {"error": "Falha ao avaliar o ticket."}
            # Commit the evaluation and its checkpoint together.
            self.repository.complete(db, claim, result)
            db.commit()
