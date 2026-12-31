"""Public messages only. Ticket contents, model output and human comments stay verbatim."""

import re
from typing import Literal

Language = Literal["pt-BR", "en-US"]

# Stable API codes, with the existing service messages as the Portuguese catalog.
ERRORS = {
    "EVALUATION_NOT_FOUND": ("Avaliação não encontrada.", "Evaluation not found."),
    "SCENARIO_NOT_FOUND": ("Cenário não encontrado.", "Scenario not found."),
    "SCENARIO_ANALYSIS_FAILED": ("Não foi possível analisar os cenários. Verifique o ticket e os índices.",
                                 "Could not analyze scenarios. Check the ticket and indexes."),
    "REQUIREMENT_PROPOSAL_FAILED": ("Falha ao gerar ou revisar requisitos.", "Could not generate or review requirements."),
    "TEST_PROPOSAL_FAILED": ("Falha ao gerar ou revisar casos de teste.", "Could not generate or review test cases."),
    "DEFECT_INDEX_MISSING": (
        "Índice de defeitos não encontrado. Execute uma sincronização completa antes de consultar defeitos existentes.",
        "Defect index not found. Run a full sync before searching for existing defects.",
    ),
    "CONTEXT_LIMIT_EXCEEDED": (
        "O conteúdo excede o contexto disponível. Reduza as evidências ou use uma janela de contexto maior.",
        "The content exceeds the available context. Reduce the evidence or use a larger context window.",
    ),
    "INCONSISTENT_EVALUATION": ("Evidências inconsistentes após duas tentativas. Nenhuma nota foi salva.",
                                "Inconsistent evidence after two attempts. No score was saved."),
    "EVALUATION_FAILED": ("Não foi possível concluir a avaliação. Tente novamente.",
                          "Could not complete the evaluation. Please try again."),
    "AZURE_UNAVAILABLE": ("Não foi possível acessar o Azure DevOps.", "Could not reach Azure DevOps."),
    "AZURE_QUERY_FAILED": ("Confira os filtros e o acesso ao Azure DevOps.", "Check the filters and access to Azure DevOps."),
    "BATCH_LIMIT_EXCEEDED": ("Mais de 500 tickets encontrados. Refine os filtros.", "More than 500 tickets found. Narrow your filters."),
    "BATCH_SELECTION_UNAVAILABLE": ("Seleção indisponível neste projeto. Refaça a busca.",
                                    "Selection unavailable for this project. Search again."),
    "BATCH_UNAVAILABLE": ("Lote indisponível.", "Batch unavailable."),
    "BATCH_STATE_CHANGED": ("O estado do lote mudou. Atualize a lista.", "The batch status changed. Refresh the list."),
    "TICKET_PROCESSED": ("Ticket já processado.", "Ticket already processed."),
    "SOURCE_DISABLED": ("Fonte desativada na configuração do projeto.", "Source disabled in the project settings."),
    "SYNC_PENDING": ("Já existe uma execução pendente para esta fonte.", "A run is already pending for this source."),
    "JOB_NOT_QUEUED": ("Somente tarefas na fila podem ser canceladas.", "Only queued jobs can be canceled."),
    "INVALID_REPORT_FILTERS": ("Verifique o lote e os filtros do relatório.", "Check the batch and report filters."),
    "AUDIT_UNAVAILABLE": ("Auditoria indisponível.", "Audit unavailable."),
    "DUPLICATE_TERM": ("Já existe um termo com esse nome no mesmo escopo.", "A term with that name already exists in this scope."),
    "GLOSSARY_CHANGED": ("O glossário mudou. Atualize a página.", "The glossary changed. Refresh the page."),
    "EXTRACTION_FAILED": ("Falha na extração. Confira os índices e o modelo.", "Extraction failed. Check the indexes and model."),
    "TERM_CHANGED": ("O termo mudou. Revise a versão atual.", "The term changed. Review the current version."),
    "TERM_NOT_FOUND": ("Termo não encontrado.", "Term not found."),
}
_ERROR_CODES = {pt: key for key, (pt, _) in ERRORS.items()}


def localized_error(detail: str, language: Language, status: int) -> tuple[str, str]:
    code = _ERROR_CODES.get(detail)
    if code:
        return code, ERRORS[code][language == "en-US"]
    match = re.fullmatch(r"Ticket #(\d+) (?:não encontrado no|not found in) Azure DevOps\.", detail)
    if match:
        action = "not found in" if language == "en-US" else "não encontrado no"
        return "TICKET_NOT_FOUND", f"Ticket #{match[1]} {action} Azure DevOps."
    match = re.fullmatch(r"Azure DevOps returned an error: (\d+)\.", detail)
    if match:
        return "AZURE_ERROR", detail if language == "en-US" else f"O Azure DevOps retornou o erro {match[1]}."
    if detail.startswith("Selecione apenas tipos elegíveis para produção · "):
        types = detail.partition(" · ")[2]
        return "INVALID_PRODUCTION_TYPES", f"Select only eligible production types · {types}" if language == "en-US" else detail
    return f"HTTP_{status}", detail


_MESSAGES = {
    "Buscando ticket…": "Fetching ticket…",
    "Avaliação atualizada. Reutilizando resultado.": "Evaluation up to date. Reusing the result.",
    "Resumindo ticket...": "Summarizing ticket…",
    "Consultando requisitos…": "Looking up requirements…",
    "Consultando casos de teste…": "Looking up test cases…",
    "Consultando defeitos existentes…": "Looking up existing defects…",
    "Preparando resumos dos defeitos...": "Preparing defect summaries…",
    "Comparando defeitos e analisando cobertura dos testes...": "Comparing defects and analyzing test coverage…",
    "Analisando cobertura dos testes...": "Analyzing test coverage…",
    "Comparando defeitos...": "Comparing defects…",
    "Gerando avaliação…": "Generating evaluation…",
    "Consultando e analisando cobertura de requisitos…": "Retrieving and analyzing requirement coverage…",
    "Salvando avaliação…": "Saving evaluation…",
    "Revalidando as evidências da avaliação…": "Rechecking evaluation evidence…",
    "Sem avaliação": "No evaluation",
    "Avaliação legada": "Legacy evaluation",
    "Conteúdo do ticket alterado": "Ticket contents changed",
    "Consulta ainda não realizada": "Check not yet performed",
    "Resultado técnico incompleto": "Incomplete technical result",
    "Versão indisponível": "Version unavailable",
    "Revisão ou versão alterada": "Revision or version changed",
    "Sem auditoria": "No audit",
    "Análise técnica incompleta.": "Incomplete technical analysis.",
    "Falha ao avaliar o ticket.": "Ticket evaluation failed.",
    "Aguardando execução": "Waiting to run",
    "Preparando fontes": "Preparing sources",
    "Finalizada": "Completed",
    "Interrompida": "Interrupted",
    "Cancelada": "Canceled",
    "Falha": "Failed",
    "Falha interna na tarefa.": "Internal job error.",
    "Processo interrompido. Confira o índice antes de repetir.": "Process interrupted. Check the index before retrying.",
    "Sem coleções configuradas": "No collections configured",
    "Contagem divergente no Chroma": "Chroma count mismatch",
    "Carga inicial necessária": "Initial sync required",
    "Confira a configuração e o índice publicado": "Check the settings and published index",
    "Confira os arquivos de origem e execute uma carga completa.": "Check source files and run a full sync.",
    "Serviço externo indisponível. Confira Azure DevOps e Ollama.": "External service unavailable. Check Azure DevOps and Ollama.",
    "Remoções pendentes. Revise os IDs com o comando sync_requirements antes de confirmar.":
        "Removals pending. Review the IDs with sync_requirements before confirming.",
    "Suíte ausente ou duplicada. Confira o plano e os nomes.": "Missing or duplicate suite. Check the plan and names.",
    "Sem base incremental compatível. Execute uma carga completa.": "No compatible incremental base. Run a full sync.",
    "Dados inválidos ou incompletos. Confira o escopo e os índices.": "Invalid or incomplete data. Check the scope and indexes.",
}
_CHANGES = {"índice": "index", "modelo": "model", "agente e prompt": "agent and prompt",
            "glossário": "glossary", "resumo": "summary", "configuração": "configuration"}
_SOURCES = {"Requisitos": "Requirements", "Casos de teste": "Test cases", "Defeitos": "Defects",
            "Documentos": "Documents", "Glossário": "Glossary"}
_DYNAMIC = (
    (r"Reutilizando (\d+) análises válidas\.", r"Reusing valid analyses (\1)."),
    (r"Revisão (.+)", r"Revision \1"),
    (r"(\d+) publicados · (\d+) para revisar", r"Published: \1 · Awaiting review: \2"),
    (r"(\d+) trechos em (\d+) coleções", r"Excerpts: \1 · Collections: \2"),
    (r"(\d+) trechos", r"Excerpts: \1"),
    (r"Plano #(\d+)", r"Plan #\1"),
    (r"Serviço externo retornou HTTP (\d+)\. Verifique o acesso\.", r"External service returned HTTP \1. Check access."),
    (r"Sincronização interrompida \((\w+)\)\. Consulte o log\.", r"Sync interrupted (\1). Check the log."),
    (r"indexando (\d+) de (\d+)", r"indexing \1 of \2"),
    (r"consultando fontes", "checking sources"),
    (r"finalizada", "completed"),
)


def operational(text: str | None, language: Language) -> str | None:
    if not text or language == "pt-BR":
        return text
    if text in _MESSAGES:
        return _MESSAGES[text]
    if text.startswith("Alteração em "):
        parts = text.removeprefix("Alteração em ").split(", ")
        return "Changes to " + ", ".join(_CHANGES.get(part, part) for part in parts)
    source, _, stage = text.partition(" · ")
    if source in _SOURCES and stage:
        return f"{_SOURCES[source]} · {operational(stage, language)}"
    for pattern, replacement in _DYNAMIC:
        if match := re.fullmatch(pattern, text):
            return match.expand(replacement)
    return text
