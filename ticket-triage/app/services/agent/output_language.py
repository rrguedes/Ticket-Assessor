"""Select narrative language before measuring a system prompt."""
from app.i18n import language


def localize_prompt(template: str) -> str:
    template = template.replace("<obligation>", agent_text("obligation"))
    template = template.replace("<pending_criteria>", agent_text("pending_criteria"))
    if language.get() != "en-US":
        return template.replace("<language>", "português")
    return template.replace("<language>", "inglês americano") + (
        "\nWrite all narrative fields and headings in US English, including examples adapted "
        "from Portuguese. Preserve verbatim quotes, source names, IDs, keys, and all schema "
        "enum values in their original language."
    )


_MESSAGES = {
    "no_defects": (
        "Nenhum outro defeito semelhante foi encontrado no índice. "
        "Isso não comprova que não exista um defeito relacionado.",
        "No similar defects were found in the index. This does not rule out a related defect.",
    ),
    "invalid_defects": (
        "Não foi possível validar as comparações com os defeitos consultados. "
        "Reprocesse a análise de defeitos similares.",
        "Unable to validate defect comparisons. Run the similar defect analysis again.",
    ),
    "requirements_unconfigured": (
        "Consulta de requisitos não configurada.",
        "Requirement lookup is not configured.",
    ),
    "requirements_unavailable": (
        "Não foi possível consultar o índice ou concluir a análise de requisitos.",
        "Unable to query the index or complete the requirements analysis.",
    ),
    "scenario_inconclusive": (
        "Evidência insuficiente. Revise os dados antes de atribuir uma lacuna.",
        "Insufficient evidence. Review the data before identifying a gap.",
    ),
    "scenario_covered": (
        "Cenário especificado e testável. Confira a versão e a execução do teste.",
        "The scenario is specified and testable. Check the test version and execution.",
    ),
    "review_behavior": (
        "Revisar a especificação do comportamento.",
        "Review the behavior specification.",
    ),
    "review_tests": (
        "Revisar as condições e verificações dos casos de teste.",
        "Review the test conditions and assertions.",
    ),
    "obligation": ("deve", "shall"),
    "pending_criteria": (
        "Critérios de aceite pendentes de esclarecimento.",
        "Acceptance criteria pending clarification.",
    ),
    "original_title": (
        "Título original",
        "Original title",
    ),
    "image": (
        "Na imagem",
        "In the image",
    ),
    "summary_limit": (
        "Resumo indisponível por limite de contexto. Evidências insuficientes.",
        "Summary unavailable due to context limits. Insufficient evidence.",
    ),
    "summary_unavailable": (
        "Resumo indisponível. Evidências insuficientes para concluir duplicidade.",
        "Summary unavailable. Insufficient evidence to confirm duplication.",
    ),
    "no_evidence": (
        "Sem evidências suficientes para avaliar a cobertura.",
        "Insufficient evidence to assess coverage.",
    ),
    "partial_context": (
        " Análise limitada a trechos pelo tamanho do contexto.",
        " Analysis limited to excerpts due to context size.",
    ),
    "shortened": (
        "Cenário abreviado pelo limite de contexto. Confirme a cobertura manualmente.",
        "Scenario shortened due to context limits. Verify coverage manually.",
    ),
    "coverage_limit": (
        "Limite de contexto insuficiente para comparar todas as evidências.",
        "Insufficient context to compare all evidence.",
    ),
    "invalid_evidence": (
        "Não foi possível validar as evidências.",
        "Evidence could not be validated.",
    ),
    "no_cases": (
        "Nenhum caso relevante foi encontrado no RAG; não há evidência suficiente para confirmar cobertura.",
        "No relevant cases were retrieved. Insufficient evidence to confirm coverage.",
    ),
    "test_limit": (
        "Limite de contexto insuficiente para comparar todos os casos.",
        "Insufficient context to compare all test cases.",
    ),
    "invalid_cases": (
        "A análise individual não pôde ser validada. Consulte os casos originais.",
        "Unable to validate individual results. Check the original test cases.",
    ),
    "empty_description": (
        "Descrição vazia.",
        "Empty description.",
    ),
    "description_limit": (
        "Descrição acima do limite de contexto. Revise o texto integral.",
        "Description exceeds the context limit. Review the full text.",
    ),
    "expected_behavior": (
        "Qual é o comportamento esperado e em que condição ele se aplica?",
        "What behavior is expected and under what condition?",
    ),
}


def agent_text(key: str) -> str:
    return _MESSAGES[key][language.get() == "en-US"]
