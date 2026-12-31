from datetime import UTC, datetime

from sqlalchemy import select

from app.database.models import BackgroundJob
from app.i18n import language
from app.schemas.batch import Action, BatchRequest, BatchView
from app.services.job_repository import QueueConflict


class BatchRepository:
    def __init__(self, sessions, scope: str):
        self.sessions = sessions
        self.scope = scope

    def _jobs(self):
        return select(BackgroundJob).where(
            BackgroundJob.kind == "batch", BackgroundJob.scope == self.scope
        )

    def history(self) -> list[BatchView]:
        with self.sessions() as db:
            rows = db.scalars(self._jobs().order_by(BackgroundJob.id.desc()))
            return [BatchView.model_validate(row) for row in rows]

    def enqueue(self, request: BatchRequest) -> BatchView:
        payload = request.model_dump()
        payload["analysis_language"] = language.get()
        payload["ids"] = list(dict.fromkeys(request.ids))
        with self.sessions.begin() as db:
            job = BackgroundJob(kind="batch", source="tickets", mode=request.mode, trigger="manual",
                                scope=self.scope, payload=payload, status="queued", stage="",
                                created_at=datetime.now(UTC))
            db.add(job)
            db.flush()
            return BatchView.model_validate(job)

    def _locked(self, db, job_id):
        job = db.scalar(self._jobs().where(BackgroundJob.id == job_id).with_for_update())
        if not job:
            raise QueueConflict("Lote indisponível.")
        return job

    def control(self, job_id: int, action: Action) -> BatchView:
        with self.sessions.begin() as db:
            job = self._locked(db, job_id)
            if action == "retry" and job.status in ("partial", "failed"):
                if job.mode == "pending" and any(r.get("retryable") for r in job.results.values()):
                    # A partial evaluation now exists, so retry its failed checks incrementally.
                    job.mode = "incremental"
                    job.payload = {**job.payload, "mode": job.mode}
                job.results = {k: v for k, v in job.results.items() if "error" not in v}
                job.progress = 100 * len(job.results) // len(job.payload["ids"])
                job.status, job.finished_at = "queued", None
            elif action == "resume" and job.status == "paused":
                job.status = "queued"
            elif action == "pause" and job.status in ("queued", "running"):
                job.status = "pausing" if job.stage else "paused"
            elif action == "cancel" and job.status in ("queued", "running", "paused", "pausing"):
                job.status = "cancelling" if job.stage else "cancelled"
                if not job.stage:
                    job.finished_at = datetime.now(UTC)
            else:
                raise QueueConflict("O estado do lote mudou. Atualize a lista.")
            return BatchView.model_validate(job)

    def claim(self) -> BatchView | None:
        # The shared worker lock guarantees any unfinished claim was interrupted.
        with self.sessions.begin() as db:
            rows = db.scalars(self._jobs().where(
                BackgroundJob.status.in_(["pausing", "cancelling"])
            ).with_for_update())
            for row in rows:
                self._settle(row)
            job = db.scalar(self._jobs().where(
                BackgroundJob.status.in_(["queued", "running"])
            ).order_by(BackgroundJob.id).limit(1).with_for_update())
            if not job:
                return None
            job.stage = next(str(i) for i in job.payload["ids"] if str(i) not in job.results)
            job.status = "running"
            job.started_at = job.started_at or datetime.now(UTC)
            return BatchView.model_validate(job)

    def _settle(self, job):
        job.stage = ""
        if job.status == "cancelling":
            job.status, job.finished_at = "cancelled", datetime.now(UTC)
        elif job.status == "pausing":
            job.status = "paused"

    def complete(self, db, claim: BatchView, result: dict):
        job = self._locked(db, claim.id)
        if job.stage != claim.stage:
            raise QueueConflict("Ticket já processado.")
        job.results = {**job.results, claim.stage: result}
        job.progress = 100 * len(job.results) // len(job.payload["ids"])
        self._settle(job)
        if job.progress == 100:
            errors = sum("error" in item for item in job.results.values())
            job.status = "succeeded" if not errors else (
                "failed" if errors == len(job.results) else "partial"
            )
            job.finished_at = datetime.now(UTC)
