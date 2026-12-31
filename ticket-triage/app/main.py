"""
FastAPI application entry point.
Registers middleware, mounts the API router and serves the static frontend.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text

from app.api.routes import batches, glossary, knowledge, reports, tickets
from app.services.agent.ticket_evaluator_agent import QUALITY_VERSION
from app.database.connection import Base, engine
from app.i18n import install

# ── Create tables (idempotent) ────────────────────────────────────────────────
with engine.begin() as connection:
    connection.execute(text("SELECT pg_advisory_xact_lock(7743, 1)"))
    Base.metadata.create_all(bind=connection)
    # Existing databases need the new columns because create_all only creates tables.
    # Even ADD COLUMN IF NOT EXISTS requests an exclusive lock in PostgreSQL.
    existing = {column["name"] for column in inspect(connection).get_columns("ticket_evaluations")}
    definitions = (
        "analysis_metadata JSON",
        "original_ticket JSON",
        "duration_seconds DOUBLE PRECISION",
        "cache_hit BOOLEAN",
        "requested_checks JSON",
        "case_proposals JSON",
        "requirement_proposals JSON",
        "quality_audit JSON",
        "test_case_coverage TEXT",
        "scenario_report JSON",
        "scenario_reviews JSON",
        "requirement_coverage JSON",
        "test_case_analysis JSON",
        "consulted_test_cases JSON NOT NULL DEFAULT '[]'",
        "consulted_requirements JSON NOT NULL DEFAULT '[]'",
        "existing_defect_analysis TEXT",
        "consulted_defects JSON NOT NULL DEFAULT '[]'",
    )
    missing = ["ADD COLUMN IF NOT EXISTS " + definition for definition in definitions
               if definition.split()[0] not in existing]
    if missing:
        connection.execute(text("ALTER TABLE ticket_evaluations " + ", ".join(missing)))

# ── Application ───────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    worker = knowledge.build_worker()
    worker.thread.start()
    try:
        yield
    finally:
        worker.stop.set()
        worker.thread.join(timeout=4)


app = FastAPI(
    lifespan=lifespan,
    title="Ticket Triage System",
    description="AI-powered Azure DevOps ticket quality evaluation.",
    version="1.0.0",
    debug=False,
    docs_url="/triage/docs",
    redoc_url="/triage/redoc",
)

install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routes ────────────────────────────────────────────────────────────────
app.include_router(reports.router, prefix="/triage")
app.include_router(batches.router, prefix="/triage")
app.include_router(tickets.router, prefix="/triage")
app.include_router(glossary.router, prefix="/triage")
app.include_router(knowledge.router, prefix="/triage")


@app.get("/triage/healthz", tags=["healthz"])
def health_check():
    return {"status": "ok", "quality_version": QUALITY_VERSION}


# ── Static frontend ───────────────────────────────────────────────────────────
_FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

for folder in ("js", "css"):
    app.mount(f"/static/{folder}", StaticFiles(directory=os.path.join(_FRONTEND_DIR, folder)))

_dist = os.path.join(_FRONTEND_DIR, "dist")
if os.path.isdir(os.path.join(_dist, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(_dist, "assets")))


@app.get("/legacy", include_in_schema=False)
async def legacy_index():
    return FileResponse(os.path.join(_FRONTEND_DIR, "index.html"))


@app.get("/", include_in_schema=False)
async def serve_index():
    index = os.path.join(_dist, "index.html")
    return FileResponse(index) if os.path.isfile(index) else await legacy_index()
