"""Organization and project isolation with optimistic revision checks."""

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.database.models import GlossaryTerm
from app.schemas.glossary import Entry
from app.services.interfaces import GlossaryRepositoryInterface
from app.services.glossary_service import Vocabulary


class GlossaryConflict(Exception):
    pass


def _entry(row):
    return Entry(
        scope="project" if row.project else "global",
        **{key: getattr(row, key) for key in Entry.model_fields if key != "scope"},
    )


class GlossaryRepository(GlossaryRepositoryInterface):
    def __init__(self, sessions, settings):
        self.sessions = sessions
        self.organization = settings.azure_devops_org_url.rstrip("/").casefold()
        self.project = settings.azure_devops_project.strip().casefold()
        if not self.project:
            raise ValueError("Missing project")

    def _scope(self):
        return (
            GlossaryTerm.organization == self.organization,
            GlossaryTerm.project.in_(["", self.project]),
        )

    def vocabulary(self):
        with self.sessions() as db:
            rows = db.scalars(select(GlossaryTerm).where(
                *self._scope(), GlossaryTerm.published.is_not(None)
            ).order_by(GlossaryTerm.id))
            return Vocabulary(self.project, [_entry(row) for row in rows])

    def entries(self):
        with self.sessions() as db:
            rows = db.scalars(select(GlossaryTerm).where(*self._scope()).order_by(GlossaryTerm.key))
            return [_entry(row) for row in rows]

    def create(self, items):
        rows = []
        with self.sessions.begin() as db:
            for item in items:
                values = item.copy()
                project = self.project if values.pop("scope") == "project" else ""
                row = GlossaryTerm(organization=self.organization, project=project,
                                   key=values["term"].casefold(), **values)
                db.add(row)
                rows.append(row)
            try:
                db.flush()
            except IntegrityError as exc:
                raise GlossaryConflict("Term already registered") from exc
            return [_entry(row) for row in rows]

    def update(self, entry, changes):
        with self.sessions.begin() as db:
            row = db.scalar(update(GlossaryTerm).where(
                *self._scope(), GlossaryTerm.id == entry.id, GlossaryTerm.revision == entry.revision,
            ).values(**changes, revision=entry.revision + 1).returning(GlossaryTerm))
            if row is None:
                raise GlossaryConflict("Concurrent edit")
            return _entry(row)
