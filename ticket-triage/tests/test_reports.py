import io
import zipfile
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.models import BackgroundJob, ProductionAudit, TicketEvaluation
from app.schemas.batch import BatchRequest
from app.schemas.reports import ProductionEvidence, ProductionReview, ReportFilters
from app.schemas.ticket import TicketData
from app.services.production import ProductionService, classify, detect_modes
from app.services.report_export import export_report
from app.services.report_metrics import coverage, escapes, gap
from app.services.reports import ReportService


@pytest.fixture
def reader():
    engine = create_engine("sqlite://")
    for model in (BackgroundJob, ProductionAudit, TicketEvaluation):
        model.__table__.create(engine)
    cfg = SimpleNamespace(azure_devops_project="Example", azure_devops_org_url="https://example.org",
                          gap_priorities={"both":"Alta","single":"Média","partial":"Baixa"},
                          production_modes={"Example":["TWC","CBL","IVOC"]}, production_fields={},
                          production_mode_fields={}, production_types={})
    with Session(engine) as db:
        yield ReportService(db, "org/example", cfg)


@pytest.mark.parametrize("value,signal,expected", [
    (True,"negative","conflict"), (True,"absent","declared"),
    (None,"positive","missing"), (False,"positive","incorrect"),
    (None,"absent","unknown"), (False,"uncertain","review"),
])
def test_classify(value, signal, expected):
    assert classify(value, signal) == expected


def test_modes_and_totals():
    modes, source = detect_modes({"tags":"TWC; CBL", "area":"IVOC"}, ["CBL","TWC","IVOC"])
    assert modes == ["CBL","TWC"] and source == "tags"
    rows = [dict(ticket="1", modes=modes, period="2026-01", field="Sim",
                 classification="declared", review="Pendente")]
    buckets = escapes(rows)
    assert len(buckets) == 3
    assert all(row["count"] == 1 and row["rate"] == 100 for row in buckets)
    assert coverage([{"a":"Inconclusiva"},{"a":"Erro"}],"a")["rate"] is None


def test_scoped_history_and_batch(reader):
    for scope, score in [("org/example", 4), ("org/example", 8), ("other/example", 10)]:
        reader.db.add(TicketEvaluation(ticket_id="1", ticket_title="=2+2", score=score,
                      feedback="OK", verdict="OK", analysis_metadata={"scope":scope},
                      scenario_report={"results":[dict(pairs=[], scenario={"behavior":"Stop"},
                         requirements={"status":"not_covered"}, test_status="not_covered")]}))
    reader.db.add(BackgroundJob(scope=reader.scope, kind="batch", mode="full", trigger="manual",
                  source="tickets", status="succeeded", payload={}, stage="", created_at=datetime.now(UTC),
                  results={"1":{"evaluation_id":1,"reused":True}}))
    reader.db.commit()
    rows = reader.read(ReportFilters())["tables"]
    assert rows["tickets"][0]["score"] == 8 and len(rows["tickets"]) == 1
    assert rows["gaps"][0]["priority"] == "Alta"
    assert rows["matrix"][2]["Ausente"] == 1
    assert len(reader.read(ReportFilters(perspective="history"))["tables"]["tickets"]) == 2
    previous = reader.read(ReportFilters(batch=1))["tables"]["tickets"][0]
    assert previous["score"] == 4 and previous["execution"] == "Reutilizada"
    with pytest.raises(ValueError):
        reader.read(ReportFilters(batch=2))
    assert gap(dict(requirements="Inconclusiva",tests="Total",trace="Sem par"),{}) is None


def test_export(reader):
    filters = ReportFilters()
    report = reader.read(filters)
    report["tables"]["tickets"] = [{"ticket":"1","title":"=2+2"}]
    assert "'=2+2" in export_report(report,filters,"csv").decode("utf-8-sig")
    with zipfile.ZipFile(io.BytesIO(export_report(report,filters,"xlsx"))) as xlsx:
        assert b"methodology" in xlsx.read("xl/workbook.xml")
        assert b"<f>" not in xlsx.read("xl/worksheets/sheet1.xml")


@pytest.mark.asyncio
async def test_audit_retry_and_review(reader):
    ticket = TicketData(ticket_id="42", title="Issue", revision=3, project="Example",
                        ticket_type="Bug", description="Observed in production", tags="IVOC",
                        reporting={"production":False,"created":"2026-04-02T13:00:00Z"})
    agent = AsyncMock()
    agent.run_agent.return_value = ProductionEvidence(signal="positive", quote=ticket.description,
                                                      confidence="high",reason="Observed")
    service = ProductionService(reader.cfg, reader.scope, "model", AsyncMock(
        fetch_ticket=AsyncMock(return_value=ticket)), agent)
    first = await service.audit(reader.db, "42", "incremental")
    reader.db.commit()
    again = await service.audit(reader.db, "42", "incremental")
    assert again["reused"] and again["audit_id"] == first["audit_id"]
    agent.run_agent.assert_awaited_once()
    filters = ReportFilters(dataset="production",filters={"mode":"IVOC"})
    result = reader.read(filters)["tables"]
    assert result["summary"][0]["potential"] == 1
    assert result["inconsistencies"][0]["period"] == "2026-04"
    review = ProductionReview(confirmed=True)
    assert not service.review(reader.db,"other",first["audit_id"],review)
    assert service.review(reader.db,reader.scope,first["audit_id"],review)
    assert reader.read(filters)["tables"]["summary"][0]["confirmed"] == 1
    ticket.reporting["production"] = True
    ticket.revision = 4
    await service.audit(reader.db, "42", "incremental")
    reader.db.add(TicketEvaluation(ticket_id="42", score=7, feedback="OK", verdict="OK",
                  analysis_metadata={"scope":reader.scope}, original_ticket={"revision":4},
                  scenario_report={"results":[dict(pairs=[],scenario={"behavior":"Halt"},
                     requirements={"status":"covered"},test_status="not_covered")]}))
    reader.db.commit()
    result = reader.read(filters)["tables"]
    assert result["summary"][0]["declared"] == 1
    assert result["escape_matrix"][0]["Ausente"] == 1
    assert result["tickets"][0]["review"] == "Pendente"


def test_scenario_dependencies():
    request = BatchRequest(ids=[1], checks={"check_scenarios": True,
                           "check_test_cases": False, "check_requirements": False})
    assert request.checks.check_test_cases and request.checks.check_requirements
