"""Generate and review case proposals on demand from a saved evaluation."""

from collections import Counter
from collections.abc import Awaitable

from starlette.concurrency import run_in_threadpool

from app.schemas.test_design import (
    CaseProposals, DesignContext, ReviewedProposals, ReviewInput, ReviewReport,
)
from app.services.interfaces import AgentInterface, EvaluationRepositoryInterface


class AdditionalCoverageService:
    def __init__(
        self,
        repository: EvaluationRepositoryInterface,
        recommender: AgentInterface[DesignContext, Awaitable[CaseProposals]],
        reviewer: AgentInterface[ReviewInput, Awaitable[ReviewReport]],
    ):
        self._repository = repository
        self._recommender = recommender
        self._reviewer = reviewer

    async def recommend(self, evaluation_id: int) -> ReviewedProposals | None:
        evaluation = await run_in_threadpool(self._repository.get_evaluation, evaluation_id)
        if evaluation is None:
            return None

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
        reviews = []
        if proposals.cases:
            report = await self._reviewer.run_agent(
                ReviewInput(context=context, proposals=proposals)
            )
            counts = Counter(review.case_number for review in report.reviews)
            unique = {
                review.case_number: review
                for review in report.reviews
                if counts[review.case_number] == 1
            }
            for number, case in enumerate(proposals.cases, 1):
                if number in unique:
                    reviews.append(unique[number])
                    continue
                # Retry only missing or ambiguous cases, once each. The isolated
                # proposal is always position 1 in the reviewer's input.
                single = proposals.model_copy(update={"cases": [case]})
                retry = await self._reviewer.run_agent(
                    ReviewInput(context=context, proposals=single)
                )
                if len(retry.reviews) != 1 or retry.reviews[0].case_number != 1:
                    raise ValueError("A revisão deve incluir cada proposta exatamente uma vez.")
                reviews.append(retry.reviews[0].model_copy(update={"case_number": number}))

        return ReviewedProposals(
            ticket_id=context.ticket_id, proposals=proposals, reviews=reviews
        )
