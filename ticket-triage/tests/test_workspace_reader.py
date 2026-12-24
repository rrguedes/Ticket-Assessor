from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.connection import Base
from app.database.models import Defect, TicketEvaluation
from app.schemas.ticket import DefectAnalysis, WorkspaceOverview
from app.services.workspace_reader import WorkspaceReader, _has_high_similarity


@pytest.mark.parametrize("raw", [
    None, "Legacy result", '{"Análise":{"Relação Principal":"Mesmo item"}}', "{broken",
])
def test_legacy_results_skip_structured_validation(raw):
    with patch.object(DefectAnalysis, "model_validate") as validate:
        assert not _has_high_similarity(raw)
        validate.assert_not_called()


def test_only_valid_comparisons_count_as_high_similarity():
    assert _has_high_similarity(
        '{"analysis":[{"defect_id":42,"similarity":"Alta","justification":"A",'
        '"differences":"B"}],"conclusion":"Check"}'
    )
    assert not _has_high_similarity(
        '{"analysis":[{"similarity":"Alta"}],"conclusion":"Incomplete"}'
    )


def test_overview_and_saved_evidence():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for analysis in [
            "Legacy result",
            '{"analysis": [], "conclusion": "No matches"}',
        ]:
            db.add(
                TicketEvaluation(
                    ticket_id="42",
                    score=8,
                    feedback="feedback",
                    verdict="verdict",
                    ticket_title="Map",
                    existing_defect_analysis=analysis,
                    consulted_requirements=[
                        dict(collection="CBL", page=0, content="Signal")
                    ],
                    consulted_test_cases=[
                        dict(case_id=1, title="Start", content="Open")
                    ],
                )
            )
        for project in ("First", "Other"):
            db.add(
                Defect(
                    organization="org",
                    project=project,
                    ticket_id="42",
                    revision=1,
                    ticket_data={"title": "Map", "ticket_id": "42"},
                )
            )
        db.commit()
        reader = WorkspaceReader(db, "org/", "First")
        assert reader.ticket_suggestions() == [{"ticket_id": "42", "ticket_title": "Map"}]
        overview = WorkspaceOverview.model_validate(reader.overview())
        assert len(overview.items) == 2
        assert all(row.requested_checks == ["documents", "test_cases", "existing_defects"]
                   for row in overview.items)
        assert all(row.cache_hit is None for row in overview.items)
        assert reader.evidence("requirements", "signal", 0) == [
            {"title": "CBL · p. 1", "content": "Signal"}
        ]
        assert len(reader.evidence("tests", "start", 0)) == 1
        assert len(reader.evidence("defects", "map", 0)) == 1
        assert not reader.evidence("defects", "map", 1)
    engine.dispose()
