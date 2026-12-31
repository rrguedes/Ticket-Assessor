"""Generate reviewed requirement drafts on demand for one evaluation."""

import re
from collections.abc import Awaitable

from starlette.concurrency import run_in_threadpool

from app.schemas.requirement_design import (
    RequirementContext, RequirementProposal, RequirementReport,
    RequirementReviewInput, RequirementSet,
)
from app.schemas.ticket import EvaluationResponse
from app.services.analysis_versions import artifact_metadata
from app.services.glossary_service import Vocabulary
from app.services.interfaces import AgentInterface, EvaluationRepositoryInterface


def build_context(evaluation: EvaluationResponse) -> RequirementContext:
    ticket = evaluation.original_ticket
    fields = ticket.model_dump(include={
        "title", "description", "acceptance_criteria", "repro_steps",
        "fix_description", "root_cause_description", "comments",
    }, exclude_none=True) if ticket else {
        "title": evaluation.ticket_title, "description": evaluation.ticket_description,
    }
    sources = {}
    for field, content in fields.items():
        if isinstance(content, list):
            content = "\n".join(content)
        if content:
            sources[field] = content
    # Similarity retrieval alone does not make a passage normative for this ticket.
    references = set(re.findall(
        r"\b(?:requirement|requisito|req)\s*[:#-]?\s*(\d+)\b",
        "\n".join(sources.values()), flags=re.IGNORECASE,
    ))
    for index, document in enumerate(evaluation.consulted_requirements, 1):
        if references.intersection(re.findall(r"\b\d+\b", document.content)):
            sources[f"DOC-{index}"] = document.content
    notes = []
    report = evaluation.requirement_coverage
    if report and report.status != "inconclusive":
        for item in report.requirements:
            sources[f"DOC-REQ-{item.requirement_id}"] = item.evidence
        notes = [gap.description for gap in report.gaps]
    return RequirementContext(sources=sources, coverage_notes=notes)


class RequirementService:
    def __init__(
        self,
        repository: EvaluationRepositoryInterface,
        recommender: AgentInterface[RequirementContext, Awaitable[RequirementSet]],
        reviewer: AgentInterface[RequirementReviewInput, Awaitable[RequirementSet]],
        vocabulary: Vocabulary | None = None,
    ):
        self._vocabulary = vocabulary or Vocabulary("", [])
        self._repository = repository
        self._recommender = recommender
        self._reviewer = reviewer

    async def recommend(self, evaluation_id: int) -> RequirementReport | None:
        evaluation = await run_in_threadpool(self._repository.get_evaluation, evaluation_id)
        if evaluation is None:
            return None
        if evaluation.requirement_proposals is not None:
            return RequirementReport.model_validate(evaluation.requirement_proposals)

        context = build_context(evaluation)
        context.vocabulary = self._vocabulary.context(
            "\n".join(context.sources.values()),
            evaluation.original_ticket.project if evaluation.original_ticket else None,
        )
        draft = await self._recommender.run_agent(context)
        final = await self._reviewer.run_agent(RequirementReviewInput(context=context, draft=draft))
        requirements = []
        for number, item in enumerate(final.requirements, 1):
            if item.ticket_source not in context.sources or not set(item.source_ids).issubset(context.sources):
                raise ValueError("Referência a fonte inexistente.")
            quote = item.safety_evidence
            if not quote or not any(
                quote in context.sources[key] for key in [item.ticket_source, *item.source_ids]
            ):
                item = item.model_copy(update={"safety": "A confirmar", "safety_evidence": None})
            requirements.append(RequirementProposal(
                identifier=f"REQ-{evaluation_id}-{number:02d}", **item.model_dump()
            ))
        report = RequirementReport(
            artifact=artifact_metadata("requirement_proposals"),
            ticket_id=evaluation.ticket_id, requirements=requirements,
            clarification_questions=final.clarification_questions,
        )
        saved = await run_in_threadpool(
            self._repository.save_requirement_proposals, evaluation_id, report.model_dump(mode="json")
        )
        return RequirementReport.model_validate(saved)
