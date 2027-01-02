"""Short transactions keep inference outside database sessions."""
from sqlalchemy.exc import IntegrityError

from app.database.models import ArtifactTranslation, TicketEvaluation
from app.schemas.ticket import EvaluationResponse
from app.services.interfaces import TranslationRepositoryInterface


class TranslationRepository(TranslationRepositoryInterface):
    def __init__(self, sessions, scope: str):
        self.sessions = sessions
        self.scope = scope

    def load(self, evaluation_id):
        with self.sessions() as db:
            row = db.get(TicketEvaluation, evaluation_id)
            if not row or (row.analysis_metadata or {}).get("scope") != self.scope:
                return None
            return EvaluationResponse.model_validate(row), row.scenario_report, row.scenario_reviews or {}

    def read(self, key):
        with self.sessions() as db:
            cached = db.get(ArtifactTranslation, key)
            return cached.segments if cached else None

    def save(self, key, segments):
        try:
            with self.sessions.begin() as db:
                db.add(ArtifactTranslation(cache_key=key, segments=segments))
        except IntegrityError:
            existing = self.read(key)
            if existing is None:
                raise
            return existing
        return segments
