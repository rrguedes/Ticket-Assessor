import pytest

from app.services.defect_index_sync import DefectIndexSync


def work_item(item_id, project, created_at):
    return {
        "id": item_id,
        "rev": 1,
        "fields": {"System.CreatedDate": created_at},
        "comments": [],
        "project": project,
    }


class FakeFetcher:
    def __init__(self, query_pages, fetched_items):
        self.query_pages = list(query_pages)
        self.fetched_items = list(fetched_items)
        self.queries = []
        self.fetches = []

    async def query_work_item_ids(self, project, where_clause, *, time_precision=False):
        self.queries.append((project, where_clause, time_precision))
        return self.query_pages.pop(0)

    async def fetch_work_items(self, project, work_item_ids):
        self.fetches.append((project, work_item_ids))
        return self.fetched_items.pop(0)


@pytest.mark.asyncio
async def test_incremental_sync_adds_new_items_and_keeps_project_checkpoints():
    fetcher = FakeFetcher(
        query_pages=[[10], [20], [10, 11], []],
        fetched_items=[
            [work_item(10, "MRS", "2024-06-01T10:00:00Z")],
            [work_item(20, "RUMO", "2024-06-02T10:00:00Z")],
            [
                {**work_item(10, "MRS", "2024-06-01T10:00:00Z"), "rev": 2},
                work_item(11, "MRS", "2024-06-03T10:00:00Z"),
            ],
        ],
    )
    sync = DefectIndexSync(
        fetcher,
        ["MRS", "RUMO"],
        r"RUMO\RUMO-MVP\IVOC Stabilization TWC",
        r"RUMO\RUMO-MVP\IVOC Stabilization TWC",
    )

    full_snapshot = await sync.sync("full")
    incremental_snapshot = await sync.sync("incremental", full_snapshot)

    assert [
        (item["project"], item["id"]) for item in incremental_snapshot["work_items"]
    ] == [
        ("MRS", 10),
        ("MRS", 11),
        ("RUMO", 20),
    ]
    assert len(set(incremental_snapshot["incremental_after"].values())) == 1
    assert len(fetcher.fetches) == 3
    assert fetcher.fetches[-1] == ("MRS", [10, 11])
    assert incremental_snapshot["work_items"][0]["rev"] == 2
    assert [query[2] for query in fetcher.queries] == [False, False, True, True]
    for project, clause, _ in fetcher.queries[2:]:
        checkpoint = full_snapshot["incremental_after"][project]
        assert f"[System.ChangedDate] >= '{checkpoint}'" in clause
    assert "[System.TeamProject] = 'MRS'" in fetcher.queries[0][1]
    assert "[System.CreatedDate] >= '2024-01-01'" in fetcher.queries[0][1]
    assert (
        r"[System.AreaPath] = 'RUMO\RUMO-MVP\IVOC Stabilization TWC'"
        in fetcher.queries[0][1]
    )
    assert "[System.CreatedDate] >= '" in fetcher.queries[2][1]


@pytest.mark.asyncio
async def test_incremental_sync_requires_full_snapshot_first():
    sync = DefectIndexSync(
        FakeFetcher([], []),
        ["MRS"],
        "area",
        "iteration",
    )

    with pytest.raises(ValueError, match="full defect sync"):
        await sync.sync("incremental")


@pytest.mark.asyncio
async def test_full_sync_reconciles_existing_items_to_latest_revisions():
    fetcher = FakeFetcher(
        query_pages=[[10]],
        fetched_items=[[work_item(10, "MRS", "2024-06-01T10:00:00Z")]],
    )
    fetcher.fetched_items[0][0]["rev"] = 4
    sync = DefectIndexSync(fetcher, ["MRS"], "area", "iteration")
    current_snapshot = {
        "work_items": [work_item(10, "MRS", "2024-06-01T10:00:00Z")],
        "incremental_after": {"MRS": "2026-12-14T10:00:00Z"},
    }

    reconciled = await sync.sync("full", current_snapshot)

    assert len(reconciled["work_items"]) == 1
    assert reconciled["work_items"][0]["rev"] == 4
    assert "[System.CreatedDate] >= '2024-01-01'" in fetcher.queries[0][1]
