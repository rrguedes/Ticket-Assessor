from app.schemas.batch import BatchFilters, BatchTicket
from app.services.interfaces import RequirementSourceInterface


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


class BatchQuery:
    def __init__(self, source: RequirementSourceInterface, project: str):
        self.source = source
        self.project = project

    async def search(self, filters: BatchFilters) -> list[BatchTicket]:
        clauses = ["[System.TeamProject] = @project"]
        for field, op, value in (
            ("AreaPath", "UNDER", filters.area),
            ("IterationPath", "UNDER", filters.iteration),
            ("AssignedTo", "=", filters.assigned_to),
            ("Tags", "CONTAINS", filters.tag),
        ):
            if value:
                clauses.append(f"[System.{field}] {op} {_quote(value)}")
        for field, value in (("System.WorkItemType", filters.types),
                             ("System.State", filters.states),
                             ("Microsoft.VSTS.Common.Severity", filters.severity)):
            values = [_quote(part.strip()) for part in value.split(",") if part.strip()]
            if values:
                clauses.append(f"[{field}] IN ({','.join(values)})")
        for field, days in (("CreatedDate", filters.created_days),
                            ("ChangedDate", filters.changed_days)):
            if days:
                clauses.append(f"[System.{field}] >= @Today - {days}")
        if filters.ids:
            clauses.append("[System.Id] IN (" + ",".join(map(str, filters.ids)) + ")")
        ids = await self.source.query_work_item_ids(self.project, " AND ".join(clauses))
        if len(ids) > 500:
            raise ValueError("Mais de 500 tickets encontrados. Refine os filtros.")
        items = await self.source.fetch_work_items(
            self.project, ids, fields=["System.Rev", "System.TeamProject", "System.Title", "System.State",
                                      "System.WorkItemType"], include_comments=False,
        )
        return [
            BatchTicket(id=item["id"], revision=item.get("rev") or f.get("System.Rev"), title=f.get("System.Title", ""),
                        type=f.get("System.WorkItemType", ""), state=f.get("System.State", ""))
            for item in items
            if (f := item["fields"]).get("System.TeamProject", "").casefold() == self.project.casefold()
        ]
