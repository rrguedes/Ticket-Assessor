"""
SQLAlchemy ORM models.
Single Responsibility: Only defines the database schema.
"""

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.sql import func

from app.database.connection import Base


class ArtifactTranslation(Base):
    __tablename__ = "artifact_translations"

    cache_key = Column(String(64), primary_key=True)
    segments = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ProductionAudit(Base):
    __tablename__ = "production_audits"

    id = Column(Integer, primary_key=True)
    scope = Column(String(800), nullable=False, index=True)
    ticket_id = Column(String(100), nullable=False, index=True)
    revision = Column(Integer)
    signature = Column(String(64), nullable=False)
    snapshot = Column(JSON, nullable=False)
    decision = Column(JSON, nullable=False)
    review = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class KnowledgeSettings(Base):
    __tablename__ = "knowledge_settings"

    scope = Column(String(800), primary_key=True)
    policy = Column(JSON, nullable=False)
    next_run = Column(DateTime(timezone=True))


class BackgroundJob(Base):
    __tablename__ = "background_jobs"

    id = Column(Integer, primary_key=True)
    scope = Column(String(800), index=True, nullable=False)
    kind = Column(String(40), nullable=False)
    source = Column(String(40), nullable=False)
    mode = Column(String(20), nullable=False)
    trigger = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False)
    payload = Column(JSON, nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    stage = Column(Text, nullable=False)
    results = Column(JSON, default=dict, nullable=False)
    error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False)
    started_at = Column(DateTime(timezone=True))
    finished_at = Column(DateTime(timezone=True))


class GlossaryTerm(Base):
    __tablename__ = "glossary_terms"
    __table_args__ = (UniqueConstraint("organization", "project", "key"),)

    id = Column(Integer, primary_key=True)
    organization = Column(String(500), nullable=False)
    project = Column(String(255), nullable=False)
    key = Column(String(120), nullable=False)
    term = Column(String(120), nullable=False)
    revision = Column(Integer, default=1, nullable=False)
    status = Column(String(20), nullable=False)
    draft = Column(JSON, nullable=False)
    published = Column(JSON(none_as_null=True))
    evidence = Column(JSON, default=list, nullable=False)
    counts = Column(JSON, default=dict, nullable=False)
    confidence = Column(String(20), default="", nullable=False)
    uncertainty = Column(Text, default="", nullable=False)
    fingerprint = Column(String(64), default="", nullable=False)


class TicketEvaluation(Base):
    __tablename__ = "ticket_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(100), nullable=False, index=True)
    ticket_title = Column(Text, nullable=True)
    ticket_description = Column(Text, nullable=True)
    ticket_type = Column(String(50), nullable=True)
    ticket_state = Column(String(50), nullable=True)
    score = Column(Float, nullable=False)
    feedback = Column(Text, nullable=False)
    strengths = Column(JSON, nullable=True, default=list)
    additional_questions = Column(JSON, nullable=True, default=list)
    evaluated_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    analysis_metadata = Column(JSON, nullable=True)
    original_ticket = Column(JSON, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    cache_hit = Column(Boolean, nullable=True)
    requested_checks = Column(JSON, nullable=True)
    case_proposals = Column(JSON(none_as_null=True), nullable=True)
    requirement_proposals = Column(JSON(none_as_null=True), nullable=True)
    quality_audit = Column(JSON(none_as_null=True), nullable=True)
    verdict = Column(Text, nullable=False)
    model = Column(String(100), nullable=True)
    test_case_coverage = Column(Text, nullable=True)
    scenario_report = Column(JSON(none_as_null=True), nullable=True)
    scenario_reviews = Column(JSON(none_as_null=True), nullable=True)
    requirement_coverage = Column(JSON, nullable=True)
    test_case_analysis = Column(JSON, nullable=True)
    existing_defect_analysis = Column(Text, nullable=True)
    consulted_test_cases = Column(JSON, nullable=False, server_default=text("'[]'"))
    consulted_requirements = Column(JSON, nullable=False, server_default=text("'[]'"))
    consulted_defects = Column(JSON, nullable=False, server_default=text("'[]'"))


class Defect(Base):
    __tablename__ = "defects"

    organization = Column(Text, primary_key=True)
    project = Column(Text, primary_key=True)
    ticket_id = Column(String(100), primary_key=True)
    revision = Column(Integer, nullable=False)
    ticket_data = Column(JSON, nullable=False)
    synced_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
