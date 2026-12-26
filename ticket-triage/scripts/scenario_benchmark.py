"""Compare dense and hybrid retrieval on the same human-reviewed behaviors."""

import argparse
import asyncio
import json

from app.config import get_settings
from app.database.connection import SessionLocal
from app.services.agent.chat import chat_model_name
from app.services.agent.existing_test_case_analyzer import ExistingTestCaseAnalyzer
from app.services.agent.rag.requirement_index import WorkItemRequirementRetriever
from app.services.agent.requirement_coverage_analyzer import RequirementCoverageAnalyzer
from app.services.agent.scenario_splitter import ScenarioSplitter
from app.services.azure_devops import AzureDevOpsTicketFetcher
from app.services.evaluation_repository import PostgreSQLEvaluationRepository
from app.services.scenario_benchmark import benchmark, metrics, reviewed
from app.services.scenario_service import PROMPT_VERSION, ScenarioService
from app.services.test_case_retriever import TestCaseRetriever


async def replay(settings, examples, hybrid):
    project = settings.azure_devops_project
    service = ScenarioService(
        ScenarioSplitter(), WorkItemRequirementRetriever(settings, hybrid=hybrid),
        TestCaseRetriever(settings, settings.test_case_manifest, hybrid=hybrid),
        RequirementCoverageAnalyzer(), ExistingTestCaseAnalyzer(),
        AzureDevOpsTicketFetcher(settings.azure_devops_org_url, project, settings.azure_devops_pat),
        project, chat_model_name(settings), settings.embedding_model,
    )
    results = [(await service.evaluate(result.scenario), review) for _, result, review in examples]
    return metrics(results)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Run the configured model on reviewed scenarios")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("Expected a positive limit")
    settings = get_settings()
    with SessionLocal() as db:
        rows = PostgreSQLEvaluationRepository(db).reviewed_scenarios()
    output = {"history": benchmark(rows, settings.azure_devops_project)}
    if args.replay:
        examples = list(reviewed(rows, settings.azure_devops_project))[:args.limit]
        if not examples:
            parser.error("No human-reviewed scenarios for this project")
        output.update(model=chat_model_name(settings), embedding_model=settings.embedding_model,
                      prompt_version=PROMPT_VERSION, project=settings.azure_devops_project)
        for mode in ["dense", "hybrid"]:
            output[mode] = await replay(settings, examples, mode == "hybrid")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
