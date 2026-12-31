from sqlalchemy import func, select

from app.database.models import TicketEvaluation
from app.schemas.batch import ExecutionPlan
from app.schemas.ticket import EvaluationResponse
from app.services.analysis_versions import fingerprint, versions
from app.services.interfaces import AnalysisPlannerInterface


class SkipEvaluation(Exception):
    pass


def plan(ticket_id, revision, previous, dependencies, mode, content=None):
    metadata = (previous.analysis_metadata or {}) if previous else {}
    reasons = {}
    for check, current in dependencies.items():
        old = metadata.get("dependencies", {}).get(check)
        if not previous:
            reason = "Sem avaliação"
        elif not metadata:
            reason = "Avaliação legada"
        elif not revision or revision != metadata.get("revision"):
            reason = f"Revisão {metadata.get('revision')} → {revision}"
        elif content and content != metadata.get("content"):
            reason = "Conteúdo do ticket alterado"
        elif not old:
            reason = "Consulta ainda não realizada"
        elif check in metadata.get("retryable", []):
            reason = "Resultado técnico incompleto"
        elif None in current.values():
            reason = "Versão indisponível"
        elif current != old:
            labels = {"source": "índice", "model": "modelo", "agent": "agente e prompt",
                      "glossary": "glossário", "summary": "resumo", "embedding": "embedding"}
            reason = "Alteração em " + ", ".join(labels.get(k, "configuração")
                        for k in sorted(current.keys() | old.keys()) if old.get(k) != current.get(k))
        else:
            continue
        reasons[check] = reason
    status = "pending" if not previous else "stale" if reasons else "current"
    execute = mode == "full" or (mode == "incremental" and bool(reasons)) or mode == status
    return ExecutionPlan(ticket_id=str(ticket_id), evaluation_id=previous.id if previous else None,
                         status=status, reasons=reasons, execute=execute,
                         reuse=[] if mode == "full" or (not execute and reasons) else
                         [key for key in dependencies if key not in reasons])


class AnalysisPlanner(AnalysisPlannerInterface):
    def __init__(self, sessions, cfg, glossary, model):
        self.sessions = sessions
        self.cfg = cfg
        self.glossary = glossary
        self.model = model
        self.scope = (cfg.azure_devops_org_url.rstrip("/") + "/" + cfg.azure_devops_project).casefold()

    def _latest(self, ids):
        row = TicketEvaluation
        latest_ids = select(func.max(row.id)).where(
            row.ticket_id.in_(ids),
            (row.analysis_metadata["scope"].as_string() == self.scope) |
            (row.analysis_metadata["scope"].as_string().is_(None) &
             (func.lower(row.original_ticket["project"].as_string()) ==
              self.cfg.azure_devops_project.lower()))
        ).group_by(row.ticket_id)
        query = select(row.ticket_id, row.id, row.analysis_metadata).where(row.id.in_(latest_ids))
        latest = {}
        with self.sessions() as db:
            for item in db.execute(query):
                latest.setdefault(item.ticket_id, item)
        return latest

    def preview(self, tickets, request):
        checks = ["quality"] + [k.removeprefix("check_") for k, v in
                                request.checks.model_dump().items() if v]
        deps = versions(self.cfg, self.glossary, self.model, checks)
        latest = self._latest([str(t.id) for t in tickets])
        return [plan(t.id, t.revision, latest.get(str(t.id)), deps, request.mode) for t in tickets]

    def prepare(self, ticket, checks, mode):
        if (ticket.project or "").casefold() != self.cfg.azure_devops_project.casefold():
            raise ValueError("Ticket fora do projeto ativo.")
        deps = versions(self.cfg, self.glossary, self.model, checks)
        content = fingerprint([ticket.model_dump(mode="json"), ticket.description_images])
        previous = self._latest([ticket.ticket_id]).get(ticket.ticket_id)
        decision = plan(ticket.ticket_id, ticket.revision, previous, deps, mode, content)
        if not decision.execute and mode != "incremental":
            raise SkipEvaluation()
        saved = None
        if decision.reuse:
            with self.sessions() as db:
                saved = EvaluationResponse.model_validate(db.get(TicketEvaluation, previous.id))
        metadata = dict(scope=self.scope, revision=ticket.revision, content=content,
                        dependencies=deps, mode=mode, reasons=decision.reasons,
                        reused=decision.reuse, previous_id=decision.evaluation_id, retryable=[])
        if saved:
            metadata["artifacts"] = {
                key: value.model_dump() for key, value in saved.artifacts.items() if key in decision.reuse
            }
        if "quality" in decision.reuse:
            metadata["analysis_language"] = saved.analysis_language
        return metadata, saved
