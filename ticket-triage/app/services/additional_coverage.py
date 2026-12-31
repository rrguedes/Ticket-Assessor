"""Generate and review case proposals on demand from a saved evaluation."""

from collections import Counter
from collections.abc import Awaitable

from starlette.concurrency import run_in_threadpool

from app.schemas.test_design import (
    CaseProposals, DesignContext, ProposedCase, ReviewedProposals, ReviewInput, ReviewReport,
)
from app.services.analysis_versions import artifact_metadata
from app.services.glossary_service import Vocabulary
from app.services.interfaces import AgentInterface, EvaluationRepositoryInterface


class AdditionalCoverageService:
    def __init__(
        self,
        repository: EvaluationRepositoryInterface,
        recommender: AgentInterface[DesignContext, Awaitable[CaseProposals]],
        reviewer: AgentInterface[ReviewInput, Awaitable[ReviewReport]],
        vocabulary: Vocabulary | None = None,
    ):
        self._vocabulary = vocabulary or Vocabulary("", [])
        self._repository = repository
        self._recommender = recommender
        self._reviewer = reviewer

    async def recommend(self, evaluation_id: int) -> ReviewedProposals | None:
        evaluation = await run_in_threadpool(self._repository.get_evaluation, evaluation_id)
        if evaluation is None:
            return None
        if evaluation.case_proposals is not None:
            return ReviewedProposals.model_validate(evaluation.case_proposals)

        ticket = evaluation.original_ticket
        evidence = ticket.model_dump(
            include={"title", "description", "acceptance_criteria", "repro_steps",
                     "fix_description", "root_cause_description"},
            exclude_none=True,
        ) if ticket else {
            "title": evaluation.ticket_title or "",
            "description": evaluation.ticket_description or "",
        }
        context = DesignContext(
            vocabulary=self._vocabulary.context("\n".join(evidence.values()), ticket.project if ticket else None),
            ticket_id=evaluation.ticket_id,
            evidence=evidence,
            requirements=[item.content for item in evaluation.consulted_requirements],
            existing_cases={
                case.case_id: f"{case.title}\n{case.content}"
                for case in evaluation.consulted_test_cases
            },
            coverage=evaluation.test_case_analysis,
        )
        proposals = await self._recommender.run_agent(context)
        final_cases: list[ProposedCase] = []
        unreviewed: list[int] = []
        if proposals.cases:
            report = await self._reviewer.run_agent(
                ReviewInput(context=context, proposals=proposals)
            )
            # A single proposal and a single review have an unambiguous mapping,
            # even when the model echoes the ticket ID instead of the position.
            counts = Counter(review.case_number for review in report.reviews)
            unique = {
                review.case_number: review
                for review in report.reviews
                if counts[review.case_number] == 1
            }
            if len(proposals.cases) == 1 and len(report.reviews) == 1:
                unique = {1: report.reviews[0]}
            for number, case in enumerate(proposals.cases, 1):
                if number in unique:
                    final_cases.append(unique[number].revised_case or case)
                    continue
                # Retry only missing or ambiguous cases, once each. The isolated
                # proposal is always position 1 in the reviewer's input.
                single = proposals.model_copy(update={"cases": [case]})
                retry = await self._reviewer.run_agent(
                    ReviewInput(context=context, proposals=single)
                )
                if len(retry.reviews) != 1:
                    unreviewed.append(number)
                    final_cases.append(case)
                    continue
                final_cases.append(retry.reviews[0].revised_case or case)

        result = ReviewedProposals(
            artifact=artifact_metadata("case_proposals"),
            ticket_id=context.ticket_id,
            unreviewed_cases=unreviewed,
            proposals=CaseProposals(
                cases=final_cases,
                rationale=proposals.rationale,
                clarification_questions=proposals.clarification_questions,
            ),
        )
        saved = await run_in_threadpool(
            self._repository.save_case_proposals, evaluation_id, result.model_dump(mode="json")
        )
        return ReviewedProposals.model_validate(saved)
