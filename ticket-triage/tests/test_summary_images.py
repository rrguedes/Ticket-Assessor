from unittest.mock import Mock

import httpx
import pytest
from langchain_core.messages import AIMessage

from app.services.agent import ticket_summarizer_agent as module
from app.services.azure_devops import AzureDevOpsTicketFetcher


@pytest.mark.asyncio
@pytest.mark.parametrize("enabled", [False, True])
async def test_inline_images_are_optional_and_private(monkeypatch, enabled):
    root = "https://dev.azure.com/org"
    path = "/_apis/wit/attachments/00000000-0000-0000-0000-00000000000"
    html = (
        f'<img src="https://external.example{path}0">'
        f'<img src="{root}{path}1"><img src="{root}/P{path}2?fileName=a.png">'
        f'<img src="{root}{path}2"><img src="{root}{path}3"><img src="{root}{path}4">'
    )
    downloads = []

    def respond(request):
        assert request.url.host == "dev.azure.com"
        if request.url.path.endswith("/comments"):
            return httpx.Response(200, json={"comments": []})
        if "/attachments/" in request.url.path:
            assert request.headers["Authorization"].startswith("Basic ")
            downloads.append(request.url.path[-1])
            if downloads[-1] == "1":
                return httpx.Response(403)
            if downloads[-1] == "3":
                return httpx.Response(200, content=b"not an image")
            return httpx.Response(200, content=b"\x89PNG\r\n\x1a\n")
        return httpx.Response(200, json={"id": 7, "fields": {"System.Description": html}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client)
    source = AzureDevOpsTicketFetcher(root, "P", "token", include_images=enabled)
    ticket = await source.fetch_ticket("7")
    assert downloads == (["1", "2", "3"] if enabled else [])
    assert ticket.description_images == (["data:image/png;base64,iVBORw0KGgo="] if enabled else [])
    assert "description_images" not in ticket.model_dump()
    assert "[Imagem anexada ao ticket]" in ticket.description


@pytest.mark.parametrize("failed", [False, True])
def test_visual_summary_and_text_retry(sample_ticket, monkeypatch, failed):
    url = "data:image/png;base64,iVBORw0KGgo="
    ticket = sample_ticket.model_copy(update={"description_images": [url]})
    invoke = Mock()
    result = {"messages": [AIMessage(content="Resumo")]}
    invoke.side_effect = [ValueError(), result] if failed else [result]
    monkeypatch.setattr(module, "_summary_model", Mock())
    monkeypatch.setattr(module, "create_agent", Mock(return_value=Mock(invoke=invoke)))
    assert module.TicketSummarizerAgent().run_agent(ticket).endswith("Resumo")
    contents = [call.args[0]["messages"][0]["content"] for call in invoke.call_args_list]
    assert contents[0][1] == {"type": "image_url", "image_url": {"url": url}}
    assert url not in contents[0][0]["text"]
    assert len(contents) == (2 if failed else 1)
    if failed:
        assert contents[1] == contents[0][0]["text"]
