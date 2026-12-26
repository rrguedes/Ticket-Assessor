"""
SQLAlchemy ORM models.
Single Responsibility: Only defines the database schema.
"""

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, String, Text, text
from sqlalchemy.sql import func

from app.database.connection import Base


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
