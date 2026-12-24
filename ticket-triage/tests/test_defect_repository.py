from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Defect
from app.schemas.ticket import TicketData
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.defect_repository import CachedTicketFetcher, DefectRepository
from app.services.utils.html_utils import html_to_text


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'defects.db'}")
    Defect.__table__.create(engine)
    yield sessionmaker(engine)
    engine.dispose()


@pytest.mark.asyncio
async def test_local_lookup_fallback_and_refresh(sessions):
    repo = DefectRepository(sessions, "org")
    source = AsyncMock()
    ticket = TicketData(ticket_id="42", title="Original", revision=1, ticket_type="DEFECT")
    source.fetch_ticket.return_value = ticket
    fetcher = CachedTicketFetcher(source, repo, "project")
    assert (await fetcher.fetch_ticket("42")).cache_hit is False
    assert (await fetcher.fetch_ticket("42")).cache_hit is True
    source.fetch_ticket.assert_awaited_once_with("42")
    assert repo.get("other", "42") is None
    assert DefectRepository(sessions, "other").get("project", "42") is None

    updated = ticket.model_copy(update={"revision": 2, "comments": ["Update"]})
    repo.save("project", updated)
    repo.save("project", ticket)
    assert (await fetcher.fetch_ticket("42")).model_dump() == updated.model_dump()
    assert source.fetch_ticket.await_count == 1
    repo.save_batch({"project": []}, reconcile=True)
    assert repo.get("project", "42") is None


@pytest.mark.asyncio
async def test_other_ticket_types_remain_live(sessions):
    repo = DefectRepository(sessions, "org")
    source = AsyncMock()
    source.fetch_ticket.return_value = TicketData(ticket_id="1", title="Story", ticket_type="Story")
    await CachedTicketFetcher(source, repo, "project").fetch_ticket("1")
    assert repo.get("project", "1") is None


def test_rich_text_and_custom_fields():
    raw = {
        "id": 1, "rev": 3,
        "fields": {
            "System.Description": "<style>bad</style><p>A&nbsp;&amp; B</p><img src='x'>",
            "Custom.FixDescription": "<div>Fix</div>",
            "Custom.RootCauseDescription": "<b>Cause</b>",
            "Microsoft.VSTS.TCM.ReproSteps": "<ol><li>Start</li><li><div>Stop</div></li></ol>",
        },
        "comments": ["<script>bad</script><p>1 &amp;lt; 2</p>"],
    }
    ticket = AzureDevOpsTicketFetcher.to_ticket_data(raw)
    assert ticket.description.splitlines()[0] == "A & B"
    assert "[Imagem anexada ao ticket]" in ticket.description
    assert ticket.comments == ["1 < 2"]
    assert ticket.fix_description == "Fix"
    assert ticket.root_cause_description == "Cause"
    assert ticket.repro_steps == "1. Start\n2. Stop"
    assert raw["fields"]["Custom.FixDescription"] == "<div>Fix</div>"
    assert html_to_text("<pre>foo\n  bar</pre>") == "foo\n  bar"
