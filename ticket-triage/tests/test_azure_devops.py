"""
Unit tests for AzureDevOpsTicketFetcher.
HTTP calls are mocked with unittest.mock — no real network traffic.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.services.azure_devops import AzureDevOpsTicketFetcher, _strip_html

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture
def fetcher() -> AzureDevOpsTicketFetcher:
    return AzureDevOpsTicketFetcher(
        org_url="https://dev.azure.com/test-org",
        project="TestProject",
        pat="super-secret-pat",
    )


def _make_http_response(json_data: dict) -> MagicMock:
    """Build a mock that looks like an httpx.Response."""
    resp = MagicMock()
    resp.json.return_value = json_data
    resp.raise_for_status = MagicMock()
    return resp


def _full_fields(**overrides) -> dict:
    base = {
        "System.Title": "Adicionar página de login",
        "System.Description": "<p>Precisamos de uma página de login.</p>",
        "Microsoft.VSTS.Common.AcceptanceCriteria": "<p>Usuário pode fazer login.</p>",
        "System.WorkItemType": "User Story",
        "System.State": "Active",
        "Microsoft.VSTS.Common.Priority": 2,
        "System.AssignedTo": {"displayName": "Maria Souza"},
        "System.Tags": "auth; frontend",
        "Microsoft.VSTS.Scheduling.StoryPoints": 3.0,
    }
    base.update(overrides)
    return base


# ── fetch_ticket: field mapping ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_fetch_ticket_maps_title(fetcher):
    resp = _make_http_response({"id": 1, "fields": _full_fields()})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.title == "Adicionar página de login"


@pytest.mark.asyncio
async def test_fetch_ticket_maps_ticket_type(fetcher):
    resp = _make_http_response({"id": 1, "fields": _full_fields()})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.ticket_type == "User Story"


@pytest.mark.asyncio
async def test_fetch_ticket_maps_priority_2_to_high(fetcher):
    resp = _make_http_response(
        {"id": 1, "fields": _full_fields(**{"Microsoft.VSTS.Common.Priority": 2})}
    )
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.priority == "High"


@pytest.mark.asyncio
async def test_fetch_ticket_maps_priority_1_to_critical(fetcher):
    resp = _make_http_response(
        {"id": 1, "fields": _full_fields(**{"Microsoft.VSTS.Common.Priority": 1})}
    )
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.priority == "Critical"


@pytest.mark.asyncio
async def test_fetch_ticket_maps_assigned_to_displayname(fetcher):
    resp = _make_http_response({"id": 1, "fields": _full_fields()})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.assigned_to == "Maria Souza"


@pytest.mark.asyncio
async def test_fetch_ticket_strips_html_from_description(fetcher):
    fields = _full_fields(**{"System.Description": "<p>Plain <b>text</b> here.</p>"})
    resp = _make_http_response({"id": 1, "fields": fields})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert "<p>" not in (ticket.description or "")
    assert "Plain" in (ticket.description or "")


@pytest.mark.asyncio
async def test_fetch_ticket_maps_story_points(fetcher):
    resp = _make_http_response({"id": 1, "fields": _full_fields()})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.story_points == 3.0


# ── fetch_ticket: missing / optional fields ───────────────────────────────────


@pytest.mark.asyncio
async def test_fetch_ticket_handles_missing_optional_fields(fetcher):
    resp = _make_http_response({"id": 99, "fields": {"System.Title": "Minimal"}})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("99")
    assert ticket.title == "Minimal"
    assert ticket.description is None
    assert ticket.acceptance_criteria is None
    assert ticket.assigned_to is None
    assert ticket.priority is None
    assert ticket.story_points is None
    assert ticket.repro_steps is None
    assert ticket.comments == []


@pytest.mark.asyncio
async def test_fetch_ticket_collects_comments_across_pages(fetcher):
    work_item_response = _make_http_response({"id": 1, "fields": _full_fields()})
    first_comments_page = _make_http_response(
        {
            "comments": [
                {"text": "First <b>comment</b>"},
                {"text": "   "},
                {"text": None},
            ],
            "continuationToken": "next-page",
        }
    )
    second_comments_page = _make_http_response(
        {"comments": [{"text": "Second comment"}]}
    )
    get = AsyncMock(
        side_effect=[
            work_item_response,
            first_comments_page,
            second_comments_page,
        ]
    )

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.get = get
        ticket = await fetcher.fetch_ticket("1")

    assert ticket.comments == ["First comment", "Second comment"]
    assert get.await_count == 3
    first_comments_request = get.await_args_list[1]
    second_comments_request = get.await_args_list[2]
    assert first_comments_request.args[0].endswith("/_apis/wit/workItems/1/comments")
    assert first_comments_request.kwargs["params"] == {
        "api-version": "7.1-preview.4",
        "$top": 200,
    }
    assert second_comments_request.kwargs["params"]["continuationToken"] == "next-page"


@pytest.mark.asyncio
async def test_fetch_ticket_handles_string_assigned_to(fetcher):
    fields = _full_fields(**{"System.AssignedTo": "João Silva"})
    resp = _make_http_response({"id": 1, "fields": fields})
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=resp)
        ticket = await fetcher.fetch_ticket("1")
    assert ticket.assigned_to == "João Silva"


# ── fetch_ticket: HTTP errors ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_fetch_ticket_raises_on_404(fetcher):
    mock_resp = MagicMock()
    mock_resp.status_code = 404
    mock_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
        "404 Not Found", request=MagicMock(), response=mock_resp
    )
    with patch("httpx.AsyncClient") as mc:
        mc.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_resp)
        with pytest.raises(httpx.HTTPStatusError):
            await fetcher.fetch_ticket("99999")


@pytest.mark.asyncio
@pytest.mark.parametrize("time_precision", [False, True])
async def test_query_work_item_ids_pages_using_id_cursor(fetcher, time_precision):
    first_page = _make_http_response({"workItems": [{"id": 2}, {"id": 5}]})
    second_page = _make_http_response({"workItems": [{"id": 9}]})
    post = AsyncMock(side_effect=[first_page, second_page])

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = post
        ids = await fetcher.query_work_item_ids(
            "MRS", "[System.WorkItemType] = 'Bug'", page_size=2, time_precision=time_precision
        )

    assert ids == [2, 5, 9]
    assert post.await_count == 2
    for call in post.await_args_list:
        assert call.kwargs["params"].get("timePrecision") == ("true" if time_precision else None)
    assert post.await_args_list[0].args[0].endswith("/MRS/_apis/wit/wiql")
    assert "[System.Id] > 5" in post.await_args_list[1].kwargs["json"]["query"]


@pytest.mark.asyncio
async def test_fetch_work_items_batches_ids(fetcher):
    first_batch = _make_http_response(
        {"value": [{"id": 1, "fields": _full_fields()}, {"id": 2, "fields": _full_fields()}]}
    )
    second_batch = _make_http_response(
        {"value": [{"id": 3, "fields": _full_fields()}]}
    )
    post = AsyncMock(side_effect=[first_batch, second_batch])

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = post
        items = await fetcher.fetch_work_items(
            "RUMO", [1, 2, 3], include_comments=False, batch_size=2
        )

    assert [item["id"] for item in items] == [1, 2, 3]
    assert post.await_count == 2
    assert post.await_args_list[0].kwargs["json"] == {"ids": [1, 2]}
    assert post.await_args_list[1].kwargs["json"]["ids"] == [3]
    assert post.await_args_list[0].args[0].endswith(
        "/RUMO/_apis/wit/workitemsbatch"
    )


@pytest.mark.asyncio
async def test_fetch_work_items_includes_azure_error_body(fetcher):
    error_response = _make_http_response({})
    error_response.text = '{"message":"invalid field"}'
    error_response.raise_for_status.side_effect = httpx.HTTPStatusError(
        "400 Bad Request",
        request=MagicMock(),
        response=error_response,
    )

    with patch("httpx.AsyncClient") as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=error_response
        )
        with pytest.raises(httpx.HTTPStatusError, match="invalid field"):
            await fetcher.fetch_work_items("MRS", [1])


# ── _strip_html helper ────────────────────────────────────────────────────────


def test_strip_html_removes_tags():
    assert _strip_html("<p>Hello <b>world</b></p>") == "Hello world"


def test_strip_html_returns_none_for_none():
    assert _strip_html(None) is None


def test_strip_html_returns_none_for_blank():
    assert _strip_html("   ") is None


def test_strip_html_returns_none_for_tags_only():
    assert _strip_html("<p></p>") is None
