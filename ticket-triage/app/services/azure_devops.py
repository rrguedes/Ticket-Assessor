"""
Azure DevOps ticket fetcher — concrete implementation of TicketFetcherInterface.
Single Responsibility: only interacts with the Azure DevOps REST API.
Open/Closed: extend by subclassing or swapping; no changes needed here for other providers.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import re
from collections.abc import Sequence
from urllib.parse import quote

import httpx

from app.schemas.batch import FilterOptions
from app.schemas.ticket import TicketData
from app.services.interfaces import RequirementSourceInterface, TicketFetcherInterface, TraceSourceInterface
from app.services.utils.html_utils import html_to_text, image_sources

logger = logging.getLogger(__name__)
_ATTACHMENT_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)

# Azure DevOps numeric priority → human-readable label
_PRIORITY_MAP: dict[int, str] = {
    1: "Critical",
    2: "High",
    3: "Medium",
    4: "Low",
}


def _classification_paths(node: dict, parent: str = "") -> list[str]:
    if not node.get("name"):
        return []
    path = parent + "\\" + node["name"] if parent else node["name"]
    return [path] + [
        nested for child in node.get("children") or []
        for nested in _classification_paths(child, path)
    ]


def _strip_html(text: str | None) -> str | None:
    return (html_to_text(text) or None) if text else None


class AzureDevOpsTicketFetcher(TicketFetcherInterface, RequirementSourceInterface, TraceSourceInterface):
    """Fetches Azure DevOps work items using Personal Access Token auth."""

    def __init__(self, org_url: str, project: str, pat: str, *, include_images: bool = False) -> None:
        self._include_images = include_images
        self._base_url = org_url.rstrip("/")
        self._project = project
        encoded = base64.b64encode(f":{pat}".encode()).decode()
        self._headers = {
            "Authorization": f"Basic {encoded}",
            "Accept": "application/json",
        }

    def _project_url(self, project: str) -> str:
        return f"{self._base_url}/{quote(project, safe='')}"

    async def batch_options(self) -> FilterOptions:
        base = f"{self._project_url(self._project)}/_apis/wit"

        async def read(path, **params):
            try:
                response = await client.get(
                    f"{base}/{path}", headers=self._headers,
                    params={"api-version": "7.1", **params},
                )
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError):
                return {}

        async with httpx.AsyncClient(timeout=12) as client:
            types, areas, iterations, severity = await asyncio.gather(
                read("workitemtypes"),
                read("classificationnodes/areas", **{"$depth": 14}),
                read("classificationnodes/iterations", **{"$depth": 14}),
                read("workitemtypes/Bug/fields/Microsoft.VSTS.Common.Severity",
                     **{"$expand": "all"}),
            )
        return FilterOptions(
            types={item["name"]: [s["name"] for s in item.get("states", [])]
                   for item in types.get("value", []) if not item.get("isDisabled")},
            areas=_classification_paths(areas),
            iterations=_classification_paths(iterations),
            severities=severity.get("allowedValues") or [],
        )

    async def fetch_ticket(self, ticket_id: str) -> TicketData:
        url = f"{self._project_url(self._project)}/_apis/wit/workitems/{ticket_id}"
        params = {"api-version": "7.0", "$expand": "all"}

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, headers=self._headers, params=params)
            response.raise_for_status()
            data = response.json()
            data["comments"] = await self._fetch_comments(client, ticket_id)
            ticket = self.to_ticket_data(data)
            ticket.reporting = self.reporting_fields(data["fields"])
            if self._include_images:
                html = data.get("fields", {}).get("System.Description") or ""
                project_id = data.get("fields", {}).get("System.TeamProjectId")
                ticket.description_images = await self._description_images(client, html, project_id)
        return ticket

    async def _description_images(
        self, client: httpx.AsyncClient, html: str, project_id: str | None
    ) -> list[str]:
        # Only use IDs from known Azure paths. Never send credentials to an HTML URL.
        roots = (self._base_url, self._project_url(self._project))
        if project_id and _ATTACHMENT_ID.fullmatch(project_id):
            roots += (self._project_url(project_id),)
        prefixes = tuple(f"{root}/_apis/wit/attachments/" for root in roots)
        images = []
        seen = set()
        for source in image_sources(html):
            prefix = next((item for item in prefixes if source.startswith(item)), None)
            if not prefix:
                continue
            attachment = source.removeprefix(prefix).partition("?")[0].lower()
            if not _ATTACHMENT_ID.fullmatch(attachment) or attachment in seen:
                continue
            seen.add(attachment)
            url = f"{prefixes[1]}{attachment}"
            try:
                async with client.stream(
                    "GET", url, params={"api-version": "7.0"},
                    headers={**self._headers, "Accept": "application/octet-stream"},
                    timeout=8, follow_redirects=False,
                ) as response:
                    response.raise_for_status()
                    content = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(content) + len(chunk) > 5 * 1024 * 1024:
                            break
                        content.extend(chunk)
                    else:
                        if content.startswith(b"\x89PNG\r\n\x1a\n"):
                            mime = "image/png"
                        elif content.startswith(b"\xff\xd8\xff"):
                            mime = "image/jpeg"
                        else:
                            mime = None
                        if mime:
                            images.append(f"data:{mime};base64,{base64.b64encode(content).decode()}")
            except httpx.HTTPError:
                logger.warning("Não foi possível baixar uma imagem da descrição.")
            if len(seen) >= 3:
                break
        return images

    def reporting_fields(self, fields):
        from app.config import get_settings
        cfg = get_settings()
        production = cfg.production_fields.get(self._project)
        mode = cfg.production_mode_fields.get(self._project)
        return {key: fields.get(field) for key, field in {
            "created": "System.CreatedDate", "changed": "System.ChangedDate",
            "area": "System.AreaPath", "iteration": "System.IterationPath",
            "severity": "Microsoft.VSTS.Common.Severity", "product": "Custom.Product",
            "release": "Microsoft.VSTS.Build.FoundIn", "resolved": "Microsoft.VSTS.Common.ResolvedDate",
            "production": production, "mode": mode,
        }.items()}

    @staticmethod
    def to_ticket_data(data: dict) -> TicketData:
        """Map an Azure DevOps work item to the same fields used in evaluation."""
        fields: dict = data.get("fields", {})
        priority_raw = fields.get("Microsoft.VSTS.Common.Priority")
        priority = (
            _PRIORITY_MAP.get(priority_raw, str(priority_raw)) if priority_raw else None
        )
        assigned_to_raw = fields.get("System.AssignedTo")
        if isinstance(assigned_to_raw, dict):
            assigned_to = assigned_to_raw.get("displayName")
        else:
            assigned_to = str(assigned_to_raw) if assigned_to_raw else None

        return TicketData(
            project=fields.get("System.TeamProject"),
            ticket_id=str(data.get("id", "")),
            title=fields.get("System.Title", ""),
            description=_strip_html(fields.get("System.Description")),
            acceptance_criteria=_strip_html(
                fields.get("Microsoft.VSTS.Common.AcceptanceCriteria")
            ),
            ticket_type=fields.get("System.WorkItemType"),
            state=fields.get("System.State"),
            priority=priority,
            assigned_to=assigned_to,
            tags=fields.get("System.Tags"),
            story_points=fields.get("Microsoft.VSTS.Scheduling.StoryPoints"),
            repro_steps=_strip_html(fields.get("Microsoft.VSTS.TCM.ReproSteps")),
            fix_description=_strip_html(
                fields.get("Microsoft.VSTS.TCM.FixDescription") or fields.get("Custom.FixDescription")
            ),
            root_cause_description=_strip_html(fields.get("Custom.RootCauseDescription")),
            revision=data.get("rev"),
            comments=[text for raw in data.get("comments", []) if (text := _strip_html(raw))],
        )

    async def query_work_item_ids(
        self, project: str, where_clause: str, page_size: int = 20_000,
        *, time_precision: bool = False,
    ) -> list[int]:
        """Run a paged WIQL query using the work-item ID as a stable cursor."""
        if page_size <= 0 or page_size > 20_000:
            raise ValueError("page_size must be between 1 and 20000")

        url = f"{self._project_url(project)}/_apis/wit/wiql"
        params: dict[str, str | int] = {"api-version": "7.1", "$top": page_size}
        if time_precision:
            params["timePrecision"] = "true"
        ids: list[int] = []
        last_id = 0
        async with httpx.AsyncClient(timeout=60) as client:
            while True:
                query = (
                    "SELECT [System.Id] FROM WorkItems WHERE "
                    f"{where_clause} AND [System.Id] > {last_id} "
                    "ORDER BY [System.Id]"
                )
                response = await client.post(
                    url,
                    headers=self._headers,
                    params=params,
                    json={"query": query},
                )
                response.raise_for_status()
                page = [
                    int(item["id"])
                    for item in response.json().get("workItems", [])
                    if item.get("id") is not None
                ]
                if not page:
                    return ids
                if page != sorted(set(page)) or page[0] <= last_id:
                    raise ValueError("Azure DevOps returned invalid WIQL pagination")
                ids.extend(page)
                last_id = page[-1]
                if len(page) < page_size:
                    return ids

    async def fetch_work_items(
        self,
        project: str,
        work_item_ids: Sequence[int],
        *,
        fields: Sequence[str] | None = None,
        relations: bool = False,
        include_comments: bool = True,
        batch_size: int = 200,
    ) -> list[dict]:
        """Fetch work items in batches, optionally including their paged comments."""
        if batch_size <= 0 or batch_size > 200:
            raise ValueError("batch_size must be between 1 and 200")
        if len(set(work_item_ids)) != len(work_item_ids):
            raise ValueError("work_item_ids must not contain duplicates")

        url = f"{self._project_url(project)}/_apis/wit/workitemsbatch"
        items: list[dict] = []
        async with httpx.AsyncClient(timeout=60) as client:
            for offset in range(0, len(work_item_ids), batch_size):
                batch = list(work_item_ids[offset : offset + batch_size])
                response = await client.post(
                    url,
                    headers=self._headers,
                    params={"api-version": "7.1"},
                    json={
                        "ids": batch,
                        **({"fields": list(fields)} if fields else {}),
                        **({"$expand": "Relations"} if relations else {}),
                    },
                )
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    raise httpx.HTTPStatusError(
                        f"{exc}. Azure DevOps response: {response.text[:2000]}",
                        request=exc.request,
                        response=exc.response,
                    ) from exc
                page = response.json().get("value", [])
                if {item.get("id") for item in page} != set(batch):
                    raise ValueError(
                        "Azure DevOps did not return every requested work item"
                    )
                items.extend(page)

            if include_comments and items:
                semaphore = asyncio.Semaphore(8)

                async def add_comments(item: dict) -> None:
                    async with semaphore:
                        item["comments"] = await self._fetch_comments(
                            client, str(item["id"]), project=project
                        )

                await asyncio.gather(*(add_comments(item) for item in items))
        return items

    async def trace_links(self, project: str, ids: list[int]) -> list[dict]:
        items = await self.fetch_work_items(project, ids, include_comments=False, relations=True)
        links = []
        for item in items:
            if item["fields"]["System.TeamProject"].casefold() != project.casefold():
                raise ValueError("Unexpected trace project")
            for ref in item.get("relations") or []:
                match = re.search(r"/workitems/(\d+)/?$", ref.get("url", ""), re.I)
                if match and ref["rel"] in {
                    "Microsoft.VSTS.Common.TestedBy-Forward",
                    "Microsoft.VSTS.Common.TestedBy-Reverse",
                    "System.LinkTypes.Related",
                }:
                    links.append(dict(source_id=item["id"], target_id=int(match[1]), relation=ref["rel"]))
        return links

    async def _fetch_comments(
        self,
        client: httpx.AsyncClient,
        ticket_id: str,
        *,
        project: str | None = None,
    ) -> list[str]:
        project_url = self._project_url(project or self._project)
        url = f"{project_url}/_apis/wit/workItems/{ticket_id}/comments"
        comments: list[str] = []
        continuation_token: str | None = None

        while True:
            params = {"api-version": "7.1-preview.4", "$top": 200}
            if continuation_token:
                params["continuationToken"] = continuation_token
            response = await client.get(url, headers=self._headers, params=params)
            response.raise_for_status()
            data = response.json()

            for comment in data.get("comments", []):
                if not isinstance(comment, dict):
                    continue
                text = comment.get("text")
                if isinstance(text, str):
                    comments.append(text)

            continuation_token = data.get("continuationToken")
            if not continuation_token:
                return comments
