"""Reconcile lightweight parent/revision data before downloading changed bodies."""

from app.schemas.requirement_coverage import RequirementSource
from app.services.interfaces import RequirementSourceInterface
from app.services.utils.html_utils import html_to_text

_HEADER = ["System.TeamProject", "System.WorkItemType", "System.Parent",
           "System.Title", "System.State", "System.Rev", "System.ChangedDate"]


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


class RequirementHierarchy:
    def __init__(self, source: RequirementSource, nodes: dict):
        self.source = source
        self.nodes = nodes

    def ancestors(self, item_id: int) -> list[int]:
        path = []
        seen = {item_id}
        while parent := self.nodes[item_id].get("System.Parent"):
            if parent in seen:
                raise ValueError("Cycle in requirement hierarchy")
            seen.add(parent)
            path.append(parent)
            node = self.nodes[parent]
            if node["System.TeamProject"].casefold() != self.source.project.casefold():
                return []
            if node["System.WorkItemType"] == self.source.root_type:
                roots = self.source.root_work_item_ids
                return path[::-1] if not roots or parent in roots else []
            item_id = parent
        return []


class RequirementIndexSync:
    def __init__(self, client: RequirementSourceInterface, source: RequirementSource):
        self.skipped = {}
        self.client = client
        self.source = source

    async def _fetch(self, ids, fields=None, *, ancestors=False):
        items = await self.client.fetch_work_items(
            self.source.project, sorted(ids), fields=fields, include_comments=False
        )
        if {item["id"] for item in items} != set(ids):
            raise ValueError("Incomplete requirement batch")
        for item in items:
            project = item["fields"]["System.TeamProject"]
            if not ancestors and project.casefold() != self.source.project.casefold():
                raise ValueError("Unexpected project in requirement hierarchy")
            # Unfiltered batches return the revision on the work item itself.
            if "rev" in item:
                item["fields"]["System.Rev"] = item["rev"]
        return {item["id"]: item["fields"] for item in items}

    async def sync(self, previous: dict | None = None) -> dict:
        source = self.source
        types = ", ".join(map(_literal, source.requirement_types))
        ids = await self.client.query_work_item_ids(
            source.project,
            f"[System.TeamProject] = {_literal(source.project)} AND [System.WorkItemType] IN ({types})",
        )
        nodes = {}
        pending = set(ids).union(source.root_work_item_ids)
        while pending:
            batch = await self._fetch(pending, _HEADER, ancestors=bool(nodes))
            nodes.update(batch)
            pending = {
                f["System.Parent"] for f in batch.values()
                if f["System.TeamProject"].casefold() == source.project.casefold()
                and f.get("System.Parent") and f["System.WorkItemType"] != source.root_type
            } - nodes.keys()
        if any(nodes[root]["System.WorkItemType"] != source.root_type
               for root in source.root_work_item_ids):
            raise ValueError("Invalid requirement root")
        hierarchy = RequirementHierarchy(source, nodes)
        self.skipped = {"excluded_state": 0, "outside_roots": 0}
        records = {}
        changed = []
        for item_id in ids:
            fields = nodes[item_id]
            if fields["System.State"] in source.excluded_states:
                self.skipped["excluded_state"] += 1
                continue
            path = hierarchy.ancestors(item_id)
            if not path:
                self.skipped["outside_roots"] += 1
                continue
            record = {
                "requirement_id": item_id, "project": source.project,
                "product_id": path[0], "ancestor_ids": ",".join(map(str, path)),
                "hierarchy": " > ".join(nodes[i]["System.Title"] for i in path),
                "title": fields["System.Title"], "state": fields["System.State"],
                "requirement_type": fields["System.WorkItemType"],
                "revision": fields["System.Rev"], "changed_date": fields["System.ChangedDate"],
            }
            records[str(item_id)] = record
            old = (previous or {}).get(str(item_id))
            if old and old["revision"] == record["revision"]:
                record["content"] = old["content"]
            else:
                changed.append(item_id)
        if changed:
            for item_id, fields in (await self._fetch(changed)).items():
                record = records[str(item_id)]
                if fields["System.Rev"] != record["revision"]:
                    raise ValueError("Requirement changed during sync. Retry.")
                record["content"] = "\n".join(
                    html_to_text(str(fields[key])) for key in source.content_fields if fields.get(key)
                ).strip()
                if not record["content"]:
                    raise ValueError(f"No indexable content for requirement {item_id}")
        return records
