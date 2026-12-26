"""PostgreSQL-backed job queue and recurring schedule for the active workspace."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text, update

from app.database.models import BackgroundJob, KnowledgeSettings
from app.schemas.knowledge import JobView, KnowledgePolicy, SyncRequest
from app.services.interfaces import JobRepositoryInterface
from app.services.test_plan_sync import DEFAULT_PLAN_ID, DEFAULT_SUITES


class QueueConflict(Exception):
    pass


class JobRepository(JobRepositoryInterface):
    def __init__(self, sessions, settings):
        self.sessions = sessions
        project = settings.azure_devops_project
        self.scope = f"{settings.azure_devops_org_url.rstrip('/')}/{project}".casefold()
        self.default = KnowledgePolicy(
            sources=["requirements", "defects", "documents"],
        )
        if project.casefold() == "rumo":
            self.default = KnowledgePolicy(
                sources=["requirements", "tests", "defects", "documents"],
                plan_id=DEFAULT_PLAN_ID, suites=DEFAULT_SUITES,
            )

    def _lock(self, db):
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(7741, hashtext(:scope))"), {"scope": self.scope})

    @contextmanager
    def worker_lock(self):
        # A dedicated connection owns the lock for the entire execution, across progress commits.
        with self.sessions() as db:
            engine = db.get_bind()
        if engine.dialect.name != "postgresql":
            yield True
            return
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            acquired = conn.scalar(text("SELECT pg_try_advisory_lock(7742, 1)"))
            try:
                yield acquired
            finally:
                if acquired:
                    try:
                        conn.execute(text("SELECT pg_advisory_unlock(7742, 1)"))
                    except Exception:
                        conn.invalidate()
                        raise

    def settings(self):
        with self.sessions() as db:
            row = db.get(KnowledgeSettings, self.scope)
            return (KnowledgePolicy.model_validate(row.policy), row.next_run) if row else (self.default, None)

    def configure(self, policy: KnowledgePolicy):
        with self.sessions.begin() as db:
            self._lock(db)
            row = db.get(KnowledgeSettings, self.scope)
            if not row:
                row = KnowledgeSettings(scope=self.scope)
                db.add(row)
            if not row.policy or row.policy["interval_hours"] != policy.interval_hours:
                row.next_run = (datetime.now(UTC) + timedelta(hours=policy.interval_hours)
                                if policy.interval_hours else None)
            row.policy = policy.model_dump()

    def _jobs(self):
        return select(BackgroundJob).where(
            BackgroundJob.scope == self.scope, BackgroundJob.kind == "knowledge"
        )

    def history(self):
        with self.sessions() as db:
            rows = db.scalars(self._jobs().order_by(BackgroundJob.id.desc()).limit(50))
            return [JobView.model_validate(row) for row in rows]

    def _add(self, db, request, policy, trigger):
        if request.source not in ["all", "glossary", *policy.sources]:
            raise QueueConflict("Fonte desativada na configuração do projeto.")
        pending = db.scalars(self._jobs().where(BackgroundJob.status.in_(["queued", "running"])))
        if any(request.source == "all" or row.source in ("all", request.source) for row in pending):
            raise QueueConflict("Já existe uma execução pendente para esta fonte.")
        job = BackgroundJob(
            scope=self.scope, kind="knowledge", source=request.source, mode=request.mode,
            trigger=trigger, status="queued", created_at=datetime.now(UTC),
            stage="Aguardando execução", payload=policy.model_dump(),
        )
        db.add(job)
        db.flush()
        return job

    def enqueue(self, request: SyncRequest):
        with self.sessions.begin() as db:
            self._lock(db)
            row = db.get(KnowledgeSettings, self.scope)
            policy = KnowledgePolicy.model_validate(row.policy) if row else self.default
            return JobView.model_validate(self._add(db, request, policy, "manual"))

    def cancel(self, job_id):
        with self.sessions.begin() as db:
            result = db.execute(update(BackgroundJob).where(
                BackgroundJob.scope == self.scope, BackgroundJob.id == job_id,
                BackgroundJob.kind == "knowledge",
                BackgroundJob.status == "queued",
            ).values(status="cancelled", stage="Cancelada", finished_at=datetime.now(UTC)))
            return bool(result.rowcount)

    def claim(self):
        """Caller holds worker_lock. Never replay interrupted writes automatically."""
        now = datetime.now(UTC)
        with self.sessions.begin() as db:
            self._lock(db)
            for row in db.scalars(self._jobs().where(BackgroundJob.status == "running")):
                row.status, row.stage, row.finished_at = "failed", "Interrompida", now
                row.error = "Processo interrompido. Confira o índice antes de repetir."
            db.flush()
            setting = db.get(KnowledgeSettings, self.scope)
            due = setting.next_run if setting else None
            if due and not due.tzinfo:
                due = due.replace(tzinfo=UTC)
            if due and due <= now:
                policy = KnowledgePolicy.model_validate(setting.policy)
                try:
                    self._add(db, SyncRequest(source="all", mode=policy.schedule_mode), policy, "schedule")
                except QueueConflict:
                    pass
                else:
                    setting.next_run = now + timedelta(hours=policy.interval_hours)
            job = db.scalar(self._jobs().where(BackgroundJob.status == "queued")
                            .order_by(BackgroundJob.id).limit(1).with_for_update())
            if not job:
                return None
            job.status, job.started_at, job.stage = "running", now, "Preparando fontes"
            return JobView.model_validate(job), KnowledgePolicy.model_validate(job.payload)

    def record(self, job_id, **values):
        with self.sessions.begin() as db:
            db.execute(update(BackgroundJob).where(
                BackgroundJob.id == job_id, BackgroundJob.scope == self.scope,
                BackgroundJob.kind == "knowledge",
                BackgroundJob.status == "running",
            ).values(**values))
