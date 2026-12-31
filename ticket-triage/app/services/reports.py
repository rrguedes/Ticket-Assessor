"""Consolidate saved evidence without calling the tracker or an inference service."""
import json
from collections import Counter
from urllib.parse import quote
from datetime import UTC, datetime

from sqlalchemy import select

from app.database.models import BackgroundJob, ProductionAudit, TicketEvaluation
from app.services.report_metrics import LEVELS, STATUS, coverage, coverage_label, escapes, gap, group_metrics, period, percent

UNKNOWN = "Não informado"


def matrix_for(rows):
    matrix = Counter((r["requirements"],r["tests"]) for r in rows)
    return [{"requirements":level, **{k:matrix[level,k] for k in LEVELS}} for level in LEVELS]


def resolution_days(raw):
    if raw.get("resolved") and raw.get("created"):
        delta = datetime.fromisoformat(raw["resolved"]) - datetime.fromisoformat(raw["created"])
        if delta.total_seconds() >= 0:
            return round(delta.total_seconds()/86400, 2)
    return None


def day(value):
    if not value:
        return ""
    dt = datetime.fromisoformat(value) if isinstance(value, str) else value
    return (dt.astimezone(UTC) if dt.tzinfo else dt).date().isoformat()


def flatten(record, production, batch_result):
    if production:
        raw, audit = record.snapshot, record.decision
        row = dict(ticket=record.ticket_id, audit=record.id, date=day(raw.get("created")),
                   title=raw.get("title"), type=raw.get("type"), state=raw.get("state"),
                   revision=record.revision, resolution_days=resolution_days(raw), field={True: "Sim", False: "Não"}.get(
                       raw.get("production"), "Sem informação"), **audit,
                   review=("Confirmado" if record.review["confirmed"] else "Descartado")
                   if record.review else "Pendente", comment=(record.review or {}).get("comment", ""))
    else:
        ticket = record.original_ticket or {}
        raw = ticket.get("reporting") or {}
        info = record.analysis_metadata or {}
        failed = info.get("retryable", [])
        req = record.requirement_coverage or {}
        tests = record.test_case_analysis or {}
        row = dict(ticket=record.ticket_id, evaluation=record.id, date=day(record.evaluated_at),
                   title=record.ticket_title, type=record.ticket_type, state=record.ticket_state,
                   revision=ticket.get("revision"), score=record.score, model=record.model,
                   seconds=record.duration_seconds, failure=", ".join(failed),
                   requirements="Erro" if "requirements" in failed else STATUS.get(req.get("status"), "Sem análise"),
                   tests="Erro" if "test_cases" in failed else coverage_label(
                       tests.get("overall_coverage", "Sem análise")),
                   reviewed="Sim" if record.scenario_reviews else "Não",
                   priority=ticket.get("priority"), assigned_to=ticket.get("assigned_to"),
                   tags=ticket.get("tags"))
    row["created"] = day(raw.get("created"))
    row["changed"] = day(raw.get("changed"))
    for key in ("product", "area", "iteration", "severity", "release"):
        row[key] = raw.get(key) or UNKNOWN
    row["execution"] = "Reutilizada" if batch_result.get("reused") else (
        "Parcialmente reutilizada" if not production and info.get("reused") else "Processada")
    return row


def scenarios(record):
    output = []
    if "scenarios" in (record.analysis_metadata or {}).get("retryable", []):
        return []
    for index, result in enumerate((record.scenario_report or {}).get("results", [])):
        review = (record.scenario_reviews or {}).get(str(index), {})
        pairs = result.get("pairs", [])
        trace = "Sem par"
        if any(p["formal"] is False and p["inferred"] for p in pairs):
            trace = "Vínculo ausente"
        elif any(p["formal"] for p in pairs):
            trace = "Formal"
        elif pairs:
            trace = "Indisponível"
        output.append(dict(ticket=record.ticket_id, evaluation=record.id, position=index+1,
                           behavior=result["scenario"]["behavior"],
                           requirements=STATUS[review.get("requirements", result["requirements"]["status"])],
                           tests=STATUS[review.get("tests", result["test_status"])], trace=trace,
                           reviewed="Sim" if review else "Não", pairs=pairs))
    return output


def matches(row, filters):
    for key, expected in filters.items():
        if not expected:
            continue
        if key in ("requirements", "tests"):
            if coverage_label(row.get(key)) != coverage_label(expected):
                return False
        elif key == "mode":
            if expected not in row["modes"]:
                return False
        elif key == "issue":
            if expected == "Divergência" and row["classification"] not in ("missing","incorrect","conflict"):
                return False
            if expected == "Falha técnica" and not row["failure"]:
                return False
        elif key == "band":
            low, high = map(int, expected.split("-"))
            if not low <= row["score"] < high:
                return False
        elif str(row.get(key)) != expected:
            return False
    return True


class ReportService:
    def __init__(self, db, scope, cfg, dependencies=None):
        self.dependencies = dependencies or {}
        self.db, self.scope, self.cfg = db, scope, cfg

    def _validity(self, record):
        meta = record.analysis_metadata or {}
        deps = meta.get("dependencies") or {}
        if meta.get("retryable"):
            return "Falha técnica"
        unknown = not deps
        for check, old in deps.items():
            current = self.dependencies.get(check)
            if not current:
                unknown = True
                continue
            for key, value in current.items():
                if key == "model":
                    if old.get(key) is None:
                        unknown = True
                    continue
                if value is None:
                    unknown = True
                elif old.get(key) != value:
                    return "Desatualizada"
        return "Indeterminada" if unknown else "Sem alteração local detectada"

    def read(self, filters):
        production = filters.dataset == "production"
        model = ProductionAudit if production else TicketEvaluation
        result_map = {}
        job = None
        if filters.start and filters.end and filters.start > filters.end:
            raise ValueError("Invalid date range")
        if filters.batch:
            job = self.db.scalar(select(BackgroundJob).where(
                BackgroundJob.scope == self.scope, BackgroundJob.kind == "batch",
                BackgroundJob.id == filters.batch))
            if not job or job.payload.get("purpose", "evaluation") != filters.dataset:
                raise ValueError("Lote indisponível para este relatório.")
            key = "audit_id" if production else "evaluation_id"
            result_map = {r[key]: r for r in job.results.values() if r.get(key)}
        condition = model.scope == self.scope if production else model.analysis_metadata["scope"].as_string() == self.scope
        query = select(model).where(condition)
        if job:
            query = query.where(model.id.in_(result_map))
        choices = {}
        rows, details = [], []
        seen = set()
        for record in self.db.scalars(query.order_by(model.id.desc()).execution_options(yield_per=100)):
            row = flatten(record, production, result_map.get(record.id, {}))
            if filters.start and row["date"] < filters.start.isoformat():
                continue
            if filters.end and (not row["date"] or row["date"] > filters.end.isoformat()):
                continue
            if (production or filters.perspective == "current") and row["ticket"] in seen:
                continue
            seen.add(row["ticket"])
            row["period"] = period(row, filters.period)
            if not production:
                row["validity"] = self._validity(record)
            fields = ["product","area","iteration","severity","type","state","release","execution"]
            fields += ["field","review","classification","mode"] if production else ["requirements","tests","reviewed","validity"]
            for name in fields:
                options = row["modes"] if name == "mode" else [row.get(name)]
                choices.setdefault(name, set()).update(str(v) for v in options if v)
            if not matches(row, {k:v for k,v in filters.filters.items() if k not in ("trace","gaps")}):
                continue
            if not production:
                details_for_ticket = scenarios(record)
                if filters.filters.get("trace"):
                    details_for_ticket = [r for r in details_for_ticket if r["trace"] == filters.filters["trace"]]
                if filters.filters.get("gaps"):
                    details_for_ticket = [r for r in details_for_ticket if gap(r, self.cfg.gap_priorities)]
                if not details_for_ticket and (filters.filters.get("trace") or filters.filters.get("gaps")):
                    continue
                details.extend(details_for_ticket)
                row["requirement_ids"] = [match["requirement_id"] for match in
                                          (record.requirement_coverage or {}).get("requirements", [])]
                row["case_ids"] = [item["test_case_id"] for item in
                                   (record.test_case_analysis or {}).get("analysis", [])]
                row["requirement_summary"] = (record.requirement_coverage or {}).get("summary")
                row["test_summary"] = (record.test_case_analysis or {}).get("conclusion")
                findings = (record.quality_audit or {}).get("findings", {})
                row["audited"] = [k for k,v in findings.items() if isinstance(v,dict) and v.get("status")]
                row["deficiencies"] = [k for k,v in findings.items()
                                       if isinstance(v, dict) and v.get("status") in ("absent","partial")]
                try:
                    similar = json.loads(record.existing_defect_analysis or "{}").get("analysis", [])
                    row["similar"] = [d["defect_id"] for d in similar if d.get("similarity") in ("Alta", "high")]
                except (ValueError, AttributeError, KeyError):
                    row["similar"] = []
                row["scenarios"] = len(details_for_ticket)
            rows.append(row)

        tables = {"tickets": rows}
        if production:
            totals = escapes([{**r, "period":"Total"} for r in rows])
            tables["summary"] = [r for r in totals if r["mode"] == "Consolidado"]
            tables["escapes"] = escapes(rows, filters.filters.get("mode"))
            self._escape_coverage(rows, tables)
            tables["inconsistencies"] = [r for r in rows if r["classification"] in
                                         ("missing","incorrect","conflict","review")]
        else:
            self._evaluation_tables(tables, rows, details)
            tables["summary"] = [dict(count=len(rows),
                score=round(sum(r["score"] for r in rows)/len(rows), 2) if rows else None,
                scenarios=len(details), gaps=len(tables["gaps"]),
                requirements=tables["coverage"][0]["rate"], tests=tables["coverage"][1]["rate"])]
        if job:
            tables["processing"] = [dict(ticket=t, error=r["error"]) for t,r in job.results.items()
                                    if r.get("error")]
        return dict(project=self.cfg.azure_devops_project, tables=tables,
                    choices={k:sorted(v) for k,v in choices.items()},
                    url=self.cfg.azure_devops_org_url.rstrip("/") + "/" + quote(self.cfg.azure_devops_project, safe="") + "/_workitems/edit/")

    def _escape_coverage(self, rows, tables):
        # Correlate only the same revision. Later tests cannot prove pre-release coverage.
        eligible = {row["ticket"]: row["revision"] for row in rows
                    if row["revision"] and row["field"] == "Sim"}
        details = []
        if eligible:
            query = select(TicketEvaluation).where(
                TicketEvaluation.analysis_metadata["scope"].as_string() == self.scope,
                TicketEvaluation.ticket_id.in_(eligible.keys()),
                TicketEvaluation.scenario_report.is_not(None)
            ).order_by(TicketEvaluation.id.desc())
            for record in self.db.scalars(query.execution_options(yield_per=100)):
                if (record.ticket_id in eligible and
                        (record.original_ticket or {}).get("revision") == eligible[record.ticket_id]):
                    for item in scenarios(record):
                        item.pop("pairs")
                        details.append(item)
                    del eligible[record.ticket_id]
        tables["escape_scenarios"] = details
        tables["escape_matrix"] = matrix_for(details)

    def _evaluation_tables(self, tables, rows, details):
        trace, gaps = [], []
        for item in details:
            trace.extend(dict(ticket=item["ticket"], evaluation=item["evaluation"],
                              position=item["position"], **pair) for pair in item.pop("pairs"))
            issue = gap(item, self.cfg.gap_priorities)
            if issue:
                gaps.append(issue)
        known = [pair for pair in trace if pair["formal"] is not None]
        findings = Counter(key for row in rows for key in row["deficiencies"])
        tables.update(
            quality=[dict(indicator=k,count=v,denominator=sum(k in r["audited"] for r in rows),
                          rate=percent(v,sum(k in r["audited"] for r in rows)))
                     for k,v in findings.most_common()],
            coverage=[coverage(rows,k) for k in ("requirements","tests")],
            scenarios=details,
            matrix=matrix_for(details),
            scenario_coverage=[coverage(details,k) for k in ("requirements","tests")],
            gaps=sorted(gaps,key=lambda g:g["order"]), trace=trace,
            products=group_metrics(rows,"product"), evolution=group_metrics(rows,"period"),
            recurrence=[r for r in rows if r["similar"]],
            efficiency=[dict(count=len(rows), reused=sum(r["execution"]!="Processada" for r in rows),
                             seconds=round(sum(r["seconds"] or 0 for r in rows if r["execution"]!="Reutilizada"),2),
                             failures=sum(bool(r["failure"]) for r in rows),
                             missing_scenarios=sum(not r["scenarios"] for r in rows),
                             formal_rate=percent(sum(r["formal"] for r in known),len(known)),
                             denominator=len(known))])
