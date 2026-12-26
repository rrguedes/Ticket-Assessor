"""Local work item lookup and persistence for synchronized Azure defects."""

from sqlalchemy import delete, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import sessionmaker
from starlette.concurrency import run_in_threadpool

from app.database.models import Defect
from app.schemas.ticket import TicketData
from app.services.interfaces import DefectRepositoryInterface, TicketFetcherInterface


class DefectRepository(DefectRepositoryInterface):
    def __init__(self, sessions: sessionmaker, organization: str):
        self._sessions = sessions
        self._organization = organization.rstrip("/")

    def get(self, project: str, ticket_id: str) -> TicketData | None:
        with self._sessions() as db:
            row = db.get(Defect, (self._organization, project, ticket_id))
            return TicketData.model_validate(row.ticket_data) if row else None

    def save(self, project: str, ticket: TicketData) -> None:
        self.save_batch({project: [ticket]})

    def save_batch(self, projects: dict[str, list[TicketData]], *, reconcile=False) -> None:
        with self._sessions.begin() as db:
            for project, tickets in projects.items():
                if reconcile:
                    db.execute(delete(Defect).where(
                        Defect.organization == self._organization,
                        Defect.project == project,
                        Defect.ticket_id.not_in([t.ticket_id for t in tickets]),
                    ))
                if not tickets:
                    continue
                rows = [
                    dict(organization=self._organization, project=project,
                         ticket_id=t.ticket_id, revision=t.revision or 0,
                         ticket_data=t.model_dump(mode="json"))
                    for t in tickets
                ]
                stmt = insert(Defect)
                db.execute(stmt.on_conflict_do_update(
                    index_elements=[Defect.organization, Defect.project, Defect.ticket_id],
                    set_={"revision": stmt.excluded.revision,
                          "ticket_data": stmt.excluded.ticket_data,
                          "synced_at": func.now()},
                    where=stmt.excluded.revision >= Defect.revision,
                ), rows)


class CachedTicketFetcher(TicketFetcherInterface):
    def __init__(self, source: TicketFetcherInterface, repository: DefectRepositoryInterface,
                 project: str, *, refresh: bool = False):
        self._refresh = refresh
        self._source = source
        self._repository = repository
        self._project = project

    async def fetch_ticket(self, ticket_id: str) -> TicketData:
        ticket = None if self._refresh else await run_in_threadpool(
            self._repository.get, self._project, ticket_id
        )
        if ticket is not None:
            return ticket.model_copy(update={"cache_hit": True})
        ticket = await self._source.fetch_ticket(ticket_id)
        if (ticket.ticket_type or "").casefold() in {"bug", "defect"}:
            await run_in_threadpool(self._repository.save, self._project, ticket)
        return ticket.model_copy(update={"cache_hit": False})
