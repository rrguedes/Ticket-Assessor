"""
Azure DevOps ticket fetcher — concrete implementation of TicketFetcherInterface.
Single Responsibility: only interacts with the Azure DevOps REST API.
Open/Closed: extend by subclassing or swapping; no changes needed here for other providers.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Sequence
from urllib.parse import quote

import httpx

from app.schemas.ticket import TicketData
from app.services.interfaces import TicketFetcherInterface
from app.services.utils.html_utils import html_to_text

# Azure DevOps numeric priority → human-readable label
_PRIORITY_MAP: dict[int, str] = {
    1: "Critical",
    2: "High",
    3: "Medium",
    4: "Low",
}


def _strip_html(text: str | None) -> str | None:
    return (html_to_text(text) or None) if text else None


class AzureDevOpsTicketFetcher(TicketFetcherInterface):
    """Fetches Azure DevOps work items using Personal Access Token auth."""

    def __init__(self, org_url: str, project: str, pat: str) -> None:
        self._base_url = org_url.rstrip("/")
        self._project = project
        encoded = base64.b64encode(f":{pat}".encode()).decode()
        self._headers = {
            "Authorization": f"Basic {encoded}",
            "Accept": "application/json",
        }

    def _project_url(self, project: str) -> str:
        return f"{self._base_url}/{quote(project, safe='')}"

    async def fetch_ticket(self, ticket_id: str) -> TicketData:
        url = f"{self._project_url(self._project)}/_apis/wit/workitems/{ticket_id}"
        params = {"api-version": "7.0", "$expand": "all"}

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, headers=self._headers, params=params)
            response.raise_for_status()
            data = response.json()
            data["comments"] = await self._fetch_comments(client, ticket_id)
        return self.to_ticket_data(data)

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
        self, project: str, where_clause: str, page_size: int = 20_000
    ) -> list[int]:
        """Run a paged WIQL query using the work-item ID as a stable cursor."""
        if page_size <= 0 or page_size > 20_000:
            raise ValueError("page_size must be between 1 and 20000")

        url = f"{self._project_url(project)}/_apis/wit/wiql"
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
                    params={"api-version": "7.1", "$top": page_size},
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
                    json={"ids": batch},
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
