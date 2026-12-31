import asyncio
import io
import zipfile

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from app import i18n
from app.api.routes import reports
from app.services.report_metrics import coverage
from app.services.reports import matches


@pytest.mark.parametrize("header,expected", [
    ("en-GB", "en-US"), ("en;q=0.3, pt;q=0.8", "pt-BR"), ("es, en", "en-US"),
    ("fr", "pt-BR"), ("en;q=0", "pt-BR"), ("", "pt-BR")
])
def test_negotiation(header, expected):
    assert i18n.negotiate(header) == expected


@pytest.fixture
def app():
    instance = FastAPI()
    i18n.install(instance)

    @instance.get("/triage/check")
    async def check(id: int):
        if id == 0:
            raise HTTPException(404, "Avaliação não encontrada.")

        async def events():
            await asyncio.sleep(0.01)
            yield i18n.status("Buscando ticket…")
        return StreamingResponse(events())

    class Reader:
        def read(self, filters):
            return {"project": "Sample", "tables": {"tickets": [
                {"title": "=2+2", "quote": "Sem análise", "tests": "Parcial", "score": 8.5}
            ], "matrix": [{"requirements": "Total", "Inconclusiva": 1}]}}

    instance.include_router(reports.router, prefix="/triage")
    instance.dependency_overrides[reports.service] = Reader
    return instance


async def test_parallel_streams_and_errors(app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://app") as client:
        en, pt = await asyncio.gather(*[
            client.get("/triage/check?id=1", headers={"Accept-Language": lang}) for lang in ("en", "pt")
        ])
        assert en.text == "Fetching ticket…" and pt.text == "Buscando ticket…"
        assert en.headers["content-language"] == "en-US"
        assert "Accept-Language" in pt.headers["vary"]
        response = await client.get("/triage/check?id=0", headers={"Accept-Language": "en"})
        assert response.json() == {"detail": "Evaluation not found.", "code": "EVALUATION_NOT_FOUND"}
        validation = await client.get("/triage/check")
        assert validation.json()["code"] == "VALIDATION_ERROR"
        assert "Confira" in validation.json()["detail"][0]["msg"]
    assert i18n.language.get() == "pt-BR"


@pytest.mark.parametrize("lang,title,level,sheet", [
    ("en-US", "Title", "Partial", "Methodology"), ("pt-BR", "Título", "Parcial", "Metodologia")
])
async def test_localized_exports_preserve_quotes(app, lang, title, level, sheet):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://app",
                                 headers={"Accept-Language": lang}) as client:
        csv = await client.post("/triage/reports/export/csv", json={})
        assert title in csv.text and level in csv.text and "Sem análise" in csv.text
        assert "'=2+2" in csv.text
        excel = await client.post("/triage/reports/export/xlsx", json={})
        with zipfile.ZipFile(io.BytesIO(excel.content)) as workbook:
            assert sheet.encode() in workbook.read("xl/workbook.xml")
            strings = workbook.read("xl/sharedStrings.xml").decode()
            assert title in strings and level in strings and "Sem análise" in strings
            assert b"<f>" not in workbook.read("xl/worksheets/sheet1.xml")


def test_legacy_levels_and_codes_share_metrics():
    assert matches({"tests": "Total"}, {"tests": "full"})
    assert coverage([{"tests": "full"}, {"tests": "Parcial"}], "tests")["rate"] == 50
