from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.routes.batches import repository
from app.config import get_settings
from app.i18n import language
from app.database.connection import SessionLocal, get_db
from app.services.glossary_repository import GlossaryRepository
from app.services.analysis_versions import AGENTS, versions
from app.schemas.reports import ProductionReview, ReportFilters
from app.services.production import ProductionService
from app.services.report_export import export_report
from app.services.reports import ReportService

router = APIRouter(prefix="/reports", tags=["reports"])


def service(db: Session = Depends(get_db)):
    cfg = get_settings()
    vocabulary = GlossaryRepository(SessionLocal, cfg).vocabulary()
    return ReportService(db, repository().scope, cfg, versions(cfg, vocabulary.version, None, AGENTS))


@router.post("")
def read(filters: ReportFilters, reader: ReportService = Depends(service)):
    try:
        return reader.read(filters)
    except (KeyError, ValueError) as exc:
        raise HTTPException(422, "Verifique o lote e os filtros do relatório.") from exc


@router.post("/export/{kind}")
def export(kind: Literal["csv", "xlsx"], filters: ReportFilters, reader: ReportService = Depends(service)):
    locale = language.get()
    data = export_report(read(filters, reader), filters, kind, locale)
    filename = "report" if locale == "en-US" else "relatorio"
    mime = "text/csv" if kind == "csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="{filename}.{kind}"'
    })


@router.put("/production/{audit_id}", status_code=204)
def review(audit_id: int, decision: ProductionReview, db: Session = Depends(get_db)):
    if not ProductionService.review(db, repository().scope, audit_id, decision):
        raise HTTPException(404, "Auditoria indisponível.")
