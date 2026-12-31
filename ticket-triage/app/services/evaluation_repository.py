"""
PostgreSQL-backed evaluation repository.
Single Responsibility: only handles persistence of TicketEvaluation records.
Open/Closed: swap for a different database by providing another implementation
             of EvaluationRepositoryInterface without touching business logic.
"""

from __future__ import annotations

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database.models import TicketEvaluation
from app.schemas.requirement_coverage import RequirementCoverage
from app.schemas.ticket import (
    AIEvaluationResult,
    DefectExcerpt,
    EvaluationResponse,
    RequirementExcerpt,
    TestCaseAnalysis,
    TestCaseExcerpt,
    TicketData,
)
from app.services.analysis_versions import evaluation_metadata
from app.services.interfaces import EvaluationRepositoryInterface, ScenarioRepositoryInterface


class PostgreSQLEvaluationRepository(EvaluationRepositoryInterface, ScenarioRepositoryInterface):
    """Stores and retrieves ticket evaluations in PostgreSQL via SQLAlchemy."""

    def __init__(self, db: Session, *, commit_evaluation: bool = True) -> None:
        self._commit_evaluation = commit_evaluation
        self._db = db

    def save_evaluation(
        self,
        ticket_data: TicketData,
        evaluation: AIEvaluationResult,
        *,
        scenario_report: dict | None = None,
        scenario_reviews: dict | None = None,
        analysis_metadata: dict | None = None,
        duration_seconds: float | None = None,
        requested_checks: list[str] | None = None,
        consulted_requirements: list[RequirementExcerpt] | None = None,
        consulted_test_cases: list[TestCaseExcerpt] | None = None,
        requirement_coverage: RequirementCoverage | None = None,
        test_case_analysis: TestCaseAnalysis | None = None,
        existing_defect_analysis: str | None = None,
        consulted_defects: list[DefectExcerpt] | None = None,
    ) -> EvaluationResponse:
        record = TicketEvaluation(
            ticket_id=ticket_data.ticket_id,
            scenario_report=scenario_report,
            scenario_reviews=scenario_reviews,
            analysis_metadata=evaluation_metadata(
                analysis_metadata, evaluation, requirement_coverage, test_case_analysis, existing_defect_analysis
            ),
            duration_seconds=duration_seconds,
            cache_hit=ticket_data.cache_hit,
            requested_checks=requested_checks,
            original_ticket=ticket_data.model_dump(mode="json"),
            ticket_title=ticket_data.title,
            ticket_description=ticket_data.description,
            ticket_type=ticket_data.ticket_type,
            ticket_state=ticket_data.state,
            score=evaluation.score,
            feedback=evaluation.feedback,
            strengths=evaluation.strengths,
            additional_questions=evaluation.additional_questions,
            verdict=evaluation.verdict,
            model=evaluation.model,
            quality_audit=evaluation.quality_audit.model_dump(mode="json") if evaluation.quality_audit else None,
            test_case_coverage=evaluation.test_case_coverage,
            requirement_coverage=(
                requirement_coverage.model_dump(mode="json") if requirement_coverage else None
            ),
            test_case_analysis=(
                test_case_analysis.model_dump(mode="json") if test_case_analysis else None
            ),
            existing_defect_analysis=existing_defect_analysis,
            consulted_requirements=[
                excerpt.model_dump(mode="json") for excerpt in consulted_requirements or []
            ],
            consulted_test_cases=[
                excerpt.model_dump(mode="json") for excerpt in consulted_test_cases or []
            ],
            consulted_defects=[
                excerpt.model_dump(mode="json") for excerpt in consulted_defects or []
            ],
        )
        self._db.add(record)
        if self._commit_evaluation:
            self._db.commit()
        else:
            self._db.flush()
        self._db.refresh(record)
        return EvaluationResponse.model_validate(record)

    def get_evaluation(self, evaluation_id: int) -> EvaluationResponse | None:
        record = self._db.get(TicketEvaluation, evaluation_id)
        return EvaluationResponse.model_validate(record) if record is not None else None

    def scenario_data(self, evaluation_id: int) -> tuple[dict | None, dict] | None:
        row = self._db.query(TicketEvaluation.scenario_report, TicketEvaluation.scenario_reviews).filter(
            TicketEvaluation.id == evaluation_id
        ).one_or_none()
        return (row[0], row[1] or {}) if row else None

    def save_scenarios(self, evaluation_id: int, report: dict) -> dict:
        return self._save_report(evaluation_id, TicketEvaluation.scenario_report, report)

    def review_scenario(self, evaluation_id: int, position: int, review: dict) -> bool:
        row = self._db.query(TicketEvaluation).filter_by(id=evaluation_id).with_for_update().first()
        if not row or not row.scenario_report or not 0 <= position < len(row.scenario_report["results"]):
            return False
        row.scenario_reviews = {**(row.scenario_reviews or {}), str(position): review}
        self._db.commit()
        return True

    def reviewed_scenarios(self) -> list[tuple[dict, dict]]:
        return self._db.query(TicketEvaluation.scenario_report, TicketEvaluation.scenario_reviews).filter(
            TicketEvaluation.scenario_reviews.is_not(None)
        ).order_by(TicketEvaluation.id).all()

    def save_case_proposals(self, evaluation_id: int, report: dict) -> dict:
        return self._save_report(evaluation_id, TicketEvaluation.case_proposals, report)

    def save_requirement_proposals(self, evaluation_id: int, report: dict) -> dict:
        return self._save_report(evaluation_id, TicketEvaluation.requirement_proposals, report)

    def _save_report(self, evaluation_id: int, column, report: dict) -> dict:
        # Preserve the first completed result if two requests overlap.
        self._db.execute(
            update(TicketEvaluation)
            .where(
                TicketEvaluation.id == evaluation_id,
                column.is_(None),
            )
            .values({column: report})
        )
        self._db.commit()
        return self._db.query(column).filter_by(id=evaluation_id).one()[0]

    def get_evaluations(
        self, limit: int = 20, offset: int = 0
    ) -> tuple[list[EvaluationResponse], int]:
        total = self._db.query(TicketEvaluation).count()
        rows = (
            self._db.query(TicketEvaluation)
            .order_by(TicketEvaluation.evaluated_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return [EvaluationResponse.model_validate(r) for r in rows], total

    def get_evaluations_by_ticket_id(self, ticket_id: str) -> list[EvaluationResponse]:
        rows = (
            self._db.query(TicketEvaluation)
            .filter(TicketEvaluation.ticket_id == ticket_id)
            .order_by(TicketEvaluation.evaluated_at.desc())
            .all()
        )
        return [EvaluationResponse.model_validate(r) for r in rows]
