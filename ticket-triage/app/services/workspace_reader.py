"""Read-only projections for the dashboard and evidence browser."""

import json
from urllib.parse import quote

from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.database.models import Defect, TicketEvaluation as Record
from app.schemas.ticket import DefectAnalysis, TicketData
from app.services.utils.ticket_utils import normalize_ticket


def _has_high_similarity(raw: str | None) -> bool:
    # Historical evaluations also contain prose and unstructured JSON.
    if not raw or not raw.lstrip().startswith("{"):
        return False
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return False
    if not isinstance(payload.get("analysis"), list) or "conclusion" not in payload:
        return False
    try:
        result = DefectAnalysis.model_validate(payload)
    except ValidationError:
        return False
    return any(item.similarity == "Alta" for item in result.analysis)


class WorkspaceReader:
    def __init__(self, db: Session, organization: str, project: str):
        self.db = db
        self.organization = organization.rstrip("/")
        self.project = project

    def overview(self):
        rows = self.db.execute(
            select(
                Record.id,
                Record.ticket_id,
                Record.ticket_title,
                Record.score,
                Record.evaluated_at,
                Record.ticket_type,
                Record.duration_seconds,
                Record.cache_hit,
                Record.requested_checks,
                Record.analysis_metadata["analysis_language"].as_string().label("analysis_language"),
                cast(Record.consulted_requirements, String).not_in(["[]", "null"]).label("has_docs"),
                cast(Record.consulted_test_cases, String).not_in(["[]", "null"]).label("has_tests"),
                cast(Record.consulted_defects, String).not_in(["[]", "null"]).label("has_defects"),
                Record.case_proposals.is_not(None).label("has_proposals"),
                Record.requirement_proposals.is_not(None).label("has_requirements"),
                Record.existing_defect_analysis,
                Record.test_case_coverage.is_not(None).label("coverage_checked"),
            ).order_by(Record.evaluated_at.desc(), Record.id.desc())
        )
        items = []
        for row in rows.mappings():
            item = dict(row)
            evidence = {
                "documents": item.pop("has_docs"),
                "test_cases": item.pop("has_tests") or item["coverage_checked"],
                "existing_defects": item.pop("has_defects") or item["existing_defect_analysis"],
            }
            if item["requested_checks"] is None:
                item["requested_checks"] = [key for key, found in evidence.items() if found] or None
            item["high_similarity"] = _has_high_similarity(
                item.pop("existing_defect_analysis")
            )
            items.append(item)
        return {
            "items": items,
            "project": self.project,
            "ticket_base": f"{self.organization}/{quote(self.project, safe='')}/_workitems/edit/",
        }

    def ticket_suggestions(self):
        statement = (
            select(
                Defect.ticket_id,
                Defect.ticket_data["title"].as_string().label("ticket_title"),
            )
            .where(Defect.organization == self.organization, Defect.project == self.project)
            .order_by(Defect.synced_at.desc(), Defect.ticket_id.desc())
        )
        return self.db.execute(statement).mappings().all()

    def evidence(self, kind: str, query: str, offset: int):
        if kind == "defects":
            stmt = select(Defect).where(
                Defect.organization == self.organization, Defect.project == self.project
            )
            if query:
                stmt = stmt.where(
                    Defect.ticket_id.contains(query, autoescape=True)
                    | Defect.ticket_data["title"]
                    .as_string()
                    .icontains(query, autoescape=True)
                )
            rows = self.db.scalars(
                stmt.order_by(Defect.synced_at.desc(), Defect.ticket_id)
                .offset(offset)
                .limit(21)
            )
            return [
                dict(
                    title=f"#{r.ticket_id} · {r.ticket_data['title']}",
                    content=normalize_ticket(TicketData.model_validate(r.ticket_data)),
                )
                for r in rows
            ]
        column = (
            Record.consulted_test_cases
            if kind == "tests"
            else Record.consulted_requirements
        )
        seen, results = set(), []
        for entries in self.db.scalars(select(column).order_by(Record.id.desc())):
            for entry in entries or []:
                page = entry.get("page")
                title = (
                    f"#{entry['case_id']} · {entry['title']}"
                    if kind == "tests"
                    else entry["collection"]
                    + (f" · p. {page + 1}" if page is not None else "")
                )
                content = entry["content"]
                key = (title, content)
                if (
                    key in seen
                    or query.casefold() not in (title + " " + content).casefold()
                ):
                    continue
                seen.add(key)
                if len(seen) > offset:
                    results.append(dict(title=title, content=content))
                if len(results) == 21:
                    return results
        return results
