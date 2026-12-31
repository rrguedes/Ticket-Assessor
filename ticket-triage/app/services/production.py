import re
from datetime import UTC, datetime

from sqlalchemy import select

from app.database.models import ProductionAudit
from app.schemas.batch import ExecutionPlan
from app.services.analysis_versions import context_version, fingerprint, _code
from app.services.interfaces import AgentInterface, TicketFetcherInterface


def classify(field, signal):
    if field is True:
        return "conflict" if signal == "negative" else "declared"
    if signal == "positive":
        return "missing" if field is None else "incorrect"
    if signal == "uncertain":
        return "review"
    return "unknown" if field is None and signal == "absent" else "negative"


def detect_modes(snapshot, modes):
    for key in ("mode", "tags", "area", "iteration", "description"):
        found = [mode for mode in modes if re.search(
            r"(?<!\w)" + re.escape(mode) + r"(?!\w)", str(snapshot.get(key) or ""), re.I
        )]
        if found:
            return found, key
    return ["Não identificado"], "unknown"


def signature(cfg, model):
    project = cfg.azure_devops_project
    return fingerprint([model, context_version(cfg), _code("production", "agent/production_escape_analyzer", "agent/chat"),
                        cfg.production_fields.get(project), cfg.production_modes.get(project, []),
                        cfg.production_mode_fields.get(project)])


def validate_selection(cfg, items):
    types = cfg.production_types.get(cfg.azure_devops_project, ["Bug", "Defect"])
    if any(t.type not in types for t in items):
        raise ValueError("Selecione apenas tipos elegíveis para produção · " + ", ".join(types))


def decision(ticket_id, revision, previous, version, mode):
    current = previous and revision and previous.revision == revision and previous.signature == version
    status = "current" if current else "stale" if previous else "pending"
    execute = mode == "full" or mode == status or (mode == "incremental" and not current)
    return ExecutionPlan(ticket_id=str(ticket_id), status=status, execute=bool(execute),
                         reuse=["production"] if current and mode == "incremental" else [],
                         reasons={} if current else {"production": "Revisão ou versão alterada"
                                                    if previous else "Sem auditoria"})


def preview_production(planner, tickets, request):
    validate_selection(planner.cfg, tickets)
    with planner.sessions() as db:
        rows = db.scalars(select(ProductionAudit).where(
            ProductionAudit.scope == planner.scope,
            ProductionAudit.ticket_id.in_([str(t.id) for t in tickets])
        ).order_by(ProductionAudit.id))
        latest = {row.ticket_id: row for row in rows}
        version = signature(planner.cfg, planner.model) if planner.model else None
        return [decision(t.id, t.revision, latest.get(str(t.id)), version, request.mode)
                for t in tickets]


class ProductionService:
    def __init__(self, cfg, scope, model, source: TicketFetcherInterface, analyzer: AgentInterface):
        self.cfg, self.scope, self.model = cfg, scope, model
        self.source, self.analyzer = source, analyzer

    async def audit(self, db, ticket_id, mode):
        ticket = await self.source.fetch_ticket(ticket_id)
        project = self.cfg.azure_devops_project
        if (ticket.project or "").casefold() != project.casefold() or ticket.ticket_id != ticket_id:
            raise ValueError("Project mismatch")
        if ticket.ticket_type not in self.cfg.production_types.get(project, ["Bug", "Defect"]):
            raise ValueError("Unexpected type")
        version = signature(self.cfg, self.model)
        previous = db.scalar(select(ProductionAudit).where(
            ProductionAudit.scope == self.scope, ProductionAudit.ticket_id == ticket_id
        ).order_by(ProductionAudit.id.desc()).limit(1))
        plan = decision(ticket_id, ticket.revision, previous, version if self.model else None, mode)
        if not plan.execute:
            if plan.reuse:
                return {"audit_id": previous.id, "reused": True}
            return {"skipped": True}
        db.rollback()
        snapshot = dict(ticket.reporting or {}, title=ticket.title, type=ticket.ticket_type,
                        tags=ticket.tags, state=ticket.state, priority=ticket.priority,
                        assigned_to=ticket.assigned_to)
        description = ticket.description or ""
        modes, origin = detect_modes({**snapshot, "description": description},
                                     self.cfg.production_modes.get(project, []))
        evidence = await self.analyzer.run_agent(description)
        classification = classify(snapshot.get("production"), evidence.signal)
        record = ProductionAudit(scope=self.scope, ticket_id=ticket_id, revision=ticket.revision,
                                 signature=version, snapshot=snapshot,
                                 decision=dict(evidence.model_dump(), modes=modes, origin=origin,
                                               classification=classification, model=self.model))
        db.add(record)
        db.flush()
        return {"audit_id": record.id}

    @staticmethod
    def review(db, scope, audit_id, review):
        record = db.scalar(select(ProductionAudit).where(
            ProductionAudit.scope == scope, ProductionAudit.id == audit_id
        ).with_for_update())
        if not record:
            return False
        record.review = dict(review.model_dump(), reviewed_at=datetime.now(UTC).isoformat())
        db.commit()
        return True
