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
