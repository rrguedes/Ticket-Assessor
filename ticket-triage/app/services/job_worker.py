"""Run blocking index operations away from the API event loop."""

import asyncio
import logging
from datetime import UTC, datetime
from threading import Event, Thread

from app.services.interfaces import BatchProcessorInterface, JobHandlerInterface, JobRepositoryInterface

logger = logging.getLogger(__name__)


class JobWorker:
    def __init__(self, repository: JobRepositoryInterface, handler: JobHandlerInterface,
                 batches: BatchProcessorInterface | None = None):
        self.batches = batches
        self.repository = repository
        self.handler = handler
        self.stop = Event()
        self.thread = Thread(target=self._loop, daemon=True, name="knowledge-worker")

    def _loop(self):
        while not self.stop.is_set():
            try:
                self.tick()
            except Exception:
                logger.exception("Falha ao processar a fila de sincronização")
            self.stop.wait(3)

    def tick(self):
        with self.repository.worker_lock() as acquired:
            if not acquired:
                return
            claimed = self.repository.claim()
            if not claimed:
                if self.batches:
                    self.batches.process_next()
                return
            job, policy = claimed

            def progress(percent, stage, results):
                self.repository.record(job.id, progress=percent, stage=stage, results=results)

            try:
                results = asyncio.run(self.handler.execute(job, policy, progress))
                errors = [item["error"] for item in results.values() if "error" in item]
                status = "succeeded"
                if errors:
                    status = "failed" if len(errors) == len(results) else "partial"
                self.repository.record(
                    job.id, status=status, progress=100, stage="Finalizada", results=results,
                    error=" ".join(errors) or None, finished_at=datetime.now(UTC),
                )
            except Exception as exc:
                logger.error("Falha na tarefa %s: %s", job.id, type(exc).__name__)
                self.repository.record(job.id, status="failed", stage="Falha",
                                       error="Falha interna na tarefa.", finished_at=datetime.now(UTC))
