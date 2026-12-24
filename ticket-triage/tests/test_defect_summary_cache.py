import asyncio
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.schemas.ticket import DefectExcerpt
from app.services.defect_summary_cache import DefectSummaryCache, summaries


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'cache.db'}")
    summaries.create(engine)
    yield sessionmaker(engine)
    engine.dispose()


@pytest.fixture
def defect():
    return DefectExcerpt(project="MRS", defect_id=88, title="Mapa", content="Falha", url="url")


@pytest.mark.asyncio
async def test_reuse_and_invalidation(sessions, defect):
    generate = AsyncMock(side_effect=["one", "two", "three", "four", "five"])
    cache = DefectSummaryCache(sessions, "local", "v1")
    assert await cache.get_or_create(defect, generate) == "one"
    other = DefectSummaryCache(sessions, "local", "v1")
    assert await other.get_or_create(defect, generate) == "one"
    generate.assert_awaited_once()
    changed = defect.model_copy(update={"content": "Updated"})
    assert await other.get_or_create(changed, generate) == "two"
    moved = defect.model_copy(update={"project": "Other"})
    assert await other.get_or_create(moved, generate) == "three"
    assert await DefectSummaryCache(sessions, "remote", "v1").get_or_create(defect, generate) == "four"
    assert await DefectSummaryCache(sessions, "local", "v2").get_or_create(defect, generate) == "five"


@pytest.mark.asyncio
async def test_concurrent_requests_and_retry(sessions, defect):
    generate = AsyncMock(side_effect=[" ", "valid"])
    cache = DefectSummaryCache(sessions, "local", "v1")
    with pytest.raises(ValueError):
        await cache.get_or_create(defect, generate)
    results = await asyncio.gather(*(cache.get_or_create(defect, generate) for _ in range(3)))
    assert results == ["valid"] * 3
    assert generate.await_count == 2
