"""Persistent, content-addressed summaries for retrieved defects."""
import asyncio
from collections.abc import Awaitable, Callable
from hashlib import sha256
from weakref import WeakValueDictionary

from sqlalchemy import Column, DateTime, Integer, String, Table, Text, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from starlette.concurrency import run_in_threadpool

from app.database.connection import Base
from app.schemas.ticket import DefectExcerpt, TicketData

summaries = Table(
    "defect_summaries", Base.metadata,
    Column("project", Text, primary_key=True),
    Column("defect_id", Integer, primary_key=True),
    Column("content_hash", String(64), primary_key=True),
    Column("model", Text, primary_key=True),
    Column("prompt_version", String(64), primary_key=True),
    Column("summary", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)

# Coalesce concurrent requests in the same event loop, across service instances.
_locks = WeakValueDictionary()


class DefectSummaryCache:
    def __init__(self, sessions: sessionmaker, model: str, prompt: str):
        self._sessions = sessions
        self._model = model
        self._version = sha256(prompt.encode()).hexdigest()

    def _read(self, key: dict) -> str | None:
        with self._sessions() as db:
            return db.scalar(select(summaries.c.summary).filter_by(**key))

    def _save(self, key: dict, summary: str) -> str:
        try:
            with self._sessions.begin() as db:
                db.execute(summaries.insert().values(**key, summary=summary))
        except IntegrityError:
            # Another worker may have committed this exact version first.
            existing = self._read(key)
            if existing is None:
                raise
            return existing
        return summary

    def get_ticket_summary(
        self, ticket: TicketData, project: str, content: str, generate: Callable[[str], str]
    ) -> str:
        key = dict(
            project=project,
            defect_id=int(ticket.ticket_id),
            content_hash=sha256(f"ticket:{ticket.revision}:{content}".encode()).hexdigest(),
            model=self._model,
            prompt_version=self._version,
        )
        return self._read(key) or self._save(key, generate(content))

    async def get_or_create(
        self, defect: DefectExcerpt, generate: Callable[[DefectExcerpt], Awaitable[str]]
    ) -> str:
        key = dict(
            project=defect.project,
            defect_id=defect.defect_id,
            content_hash=sha256(defect.content.encode()).hexdigest(),
            model=self._model,
            prompt_version=self._version,
        )
        lock_key = (asyncio.get_running_loop(), *key.values())
        async with _locks.setdefault(lock_key, asyncio.Lock()):
            cached = await run_in_threadpool(self._read, key)
            if cached is not None:
                return cached
            summary = (await generate(defect)).strip()
            if not summary:
                raise ValueError("Resumo de defeito vazio.")
            return await run_in_threadpool(self._save, key, summary)
