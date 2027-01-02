"""Request-scoped presentation language. Never rewrite ticket data or AI output."""
import re
from contextvars import ContextVar

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.datastructures import Headers, MutableHeaders

language = ContextVar("language", default="pt-BR")


def negotiate(header: str) -> str:
    choices = []
    for index, part in enumerate(header.lower().split(",")):
        tag, *params = part.strip().split(";")
        base = tag.strip().split("-")[0]
        if base not in ("pt", "en", "*"):
            continue
        try:
            weight = float(next((p.strip()[2:] for p in params if p.strip().startswith("q=")), "1"))
        except ValueError:
            continue
        if 0 < weight <= 1:
            choices.append((weight, -index, "en-US" if base == "en" else "pt-BR"))
    return max(choices)[2] if choices else "pt-BR"


class LanguageMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/triage/"):
            return await self.app(scope, receive, send)
        selected = negotiate(Headers(scope=scope).get("accept-language", ""))
        token = language.set(selected)

        async def localized(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Content-Language"] = selected
                headers.add_vary_header("Accept-Language")
            await send(message)

        try:
            await self.app(scope, receive, localized)
        finally:
            language.reset(token)


ERRORS = {
    "TRANSLATION_FAILED": ("Não foi possível traduzir a avaliação. O original continua disponível.", "Could not translate this evaluation. The original remains available."),
    "TRANSLATION_LIMIT": ("Um trecho excede o contexto de tradução disponível.", "A passage exceeds the available translation context."),
    "EVALUATION_NOT_FOUND": ("Avaliação não encontrada.", "Evaluation not found."),
    "AUDIT_NOT_FOUND": ("Auditoria indisponível.", "Audit unavailable."),
    "SCENARIO_NOT_FOUND": ("Cenário não encontrado.", "Scenario not found."),
    "SCENARIOS_FAILED": ("Não foi possível analisar os cenários. Verifique o ticket e os índices.", "Could not analyze scenarios. Check the ticket and indexes."),
    "REQUIREMENTS_FAILED": ("Falha ao gerar ou revisar requisitos.", "Could not generate or review requirements."),
    "TEST_CASES_FAILED": ("Falha ao gerar ou revisar casos de teste.", "Could not generate or review test cases."),
    "INVALID_REPORT": ("Verifique o lote e os filtros do relatório.", "Check the batch and report filters."),
    "INVALID_FILTERS": ("Confira os filtros e o acesso ao Azure DevOps.", "Check filters and Azure DevOps access."),
    "TOO_MANY_TICKETS": ("Mais de 500 tickets encontrados. Refine os filtros.", "More than 500 tickets found. Narrow the filters."),
    "INVALID_SELECTION": ("Seleção indisponível neste projeto. Refaça a busca.", "Selection unavailable in this project. Search again."),
    "BATCH_UNAVAILABLE": ("Lote indisponível.", "Batch unavailable."),
    "BATCH_CHANGED": ("O estado do lote mudou. Atualize a lista.", "Batch state changed. Refresh the list."),
    "ALREADY_PROCESSED": ("Ticket já processado.", "Ticket already processed."),
    "SOURCE_DISABLED": ("Fonte desativada na configuração do projeto.", "Source disabled in project settings."),
    "SOURCE_PENDING": ("Já existe uma execução pendente para esta fonte.", "This source already has a pending run."),
    "TASK_STARTED": ("Somente tarefas na fila podem ser canceladas.", "Only queued tasks can be canceled."),
    "TERM_CONFLICT": ("Já existe um termo com esse nome no mesmo escopo.", "A term with this name already exists in this scope."),
    "GLOSSARY_CHANGED": ("O glossário mudou. Atualize a página.", "The glossary changed. Refresh the page."),
    "EXTRACTION_FAILED": ("Falha na extração. Confira os índices e o modelo.", "Extraction failed. Check the indexes and model."),
    "TERM_CHANGED": ("O termo mudou. Revise a versão atual.", "The term changed. Review the current version."),
    "TERM_NOT_FOUND": ("Termo não encontrado.", "Term not found."),
    "CONTEXT_LIMIT_EXCEEDED": ("O conteúdo excede o contexto disponível. Reduza as evidências ou use uma janela de contexto maior.", "Content exceeds the available context. Reduce the evidence or use a larger context window."),
    "INCONSISTENT_EVIDENCE": ("Evidências inconsistentes após duas tentativas. Nenhuma nota foi salva.", "Evidence remained inconsistent after two attempts. No score was saved."),
    "INDEX_MISSING": ("Índice de defeitos não encontrado. Execute uma sincronização completa antes de consultar defeitos existentes.", "Defect index not found. Run a full sync before checking existing defects."),
    "EVALUATION_FAILED": ("Não foi possível concluir a avaliação. Tente novamente.", "Could not complete the evaluation. Try again."),
    "AZURE_UNAVAILABLE": ("Não foi possível acessar o Azure DevOps.", "Could not reach Azure DevOps."),
    "REQUEST_FAILED": ("Não foi possível concluir a solicitação.", "Could not complete the request."),
}

STATUS = {
    "Sem avaliação": "No evaluation",
    "Avaliação legada": "Legacy evaluation",
    "Conteúdo do ticket alterado": "Ticket content changed",
    "Consulta ainda não realizada": "Check not yet performed",
    "Resultado técnico incompleto": "Incomplete technical result",
    "Versão indisponível": "Version unavailable",
    "Revisão ou versão alterada": "Revision or version changed",
    "Sem auditoria": "No audit",
    "Requisitos": "Requirements", "Casos de teste": "Test cases", "Defeitos": "Defects",
    "Documentos": "Documents", "Glossário": "Glossary",
    "Finalizada": "Finished", "Interrompida": "Interrupted", "Falha": "Failed",
    "Preparando fontes": "Preparing sources", "Na fila": "Queued",
    "Sem coleções configuradas": "No collections configured",
    "Contagem divergente no Chroma": "Chroma count mismatch",
    "Carga inicial necessária": "Initial sync required",
    "Confira a configuração e o índice publicado": "Check settings and the published index",
    "Confira os arquivos de origem e execute uma carga completa.": "Check source files and run a full sync.",
    "Serviço externo indisponível. Confira Azure DevOps e Ollama.": "External service unavailable. Check Azure DevOps and Ollama.",
    "Remoções pendentes. Revise os IDs com o comando sync_requirements antes de confirmar.": "Pending removals. Review IDs with sync_requirements before confirming.",
    "Suíte ausente ou duplicada. Confira o plano e os nomes.": "Missing or duplicate suite. Check the plan and names.",
    "Sem base incremental compatível. Execute uma carga completa.": "No compatible baseline. Run a full sync.",
    "Dados inválidos ou incompletos. Confira o escopo e os índices.": "Invalid or incomplete data. Check scope and indexes.",
    "Buscando ticket…": "Fetching ticket…",
    "Avaliação atualizada. Reutilizando resultado.": "Evaluation up to date. Reusing result.",
    "Resumindo ticket...": "Summarizing ticket…",
    "Consultando requisitos…": "Retrieving requirements…",
    "Consultando casos de teste…": "Retrieving test cases…",
    "Consultando defeitos existentes…": "Retrieving existing defects…",
    "Preparando resumos dos defeitos...": "Preparing defect summaries…",
    "Comparando defeitos e analisando cobertura dos testes...": "Comparing defects and checking test coverage…",
    "Analisando cobertura dos testes...": "Checking test coverage…",
    "Comparando defeitos...": "Comparing defects…",
    "Gerando avaliação…": "Generating evaluation…",
    "Consultando e analisando cobertura de requisitos…": "Checking requirements coverage…",
    "Salvando avaliação…": "Saving evaluation…",
    "Revalidando as evidências da avaliação…": "Revalidating evaluation evidence…",
    "Falha ao avaliar o ticket.": "Ticket evaluation failed.",
    "Análise técnica incompleta.": "Technical analysis incomplete.",
}


def status(text):
    if not text or language.get() == "pt-BR":
        return text
    if text.startswith("Revisão "):
        return STATUS.get(text, text.replace("Revisão ", "Revision ", 1))
    if text.startswith("Alteração em "):
        terms = {"índice": "index", "modelo": "model", "agente e prompt": "agent and prompt",
                 "glossário": "glossary", "resumo": "summary", "configuração": "settings"}
        return "Changes to " + ", ".join(terms.get(k, k) for k in text.removeprefix("Alteração em ").split(", "))
    if " · " in text:
        return " · ".join(status(part) for part in text.split(" · "))
    if match := re.fullmatch(r"indexando (\d+) de (\d+)", text):
        return f"indexing {match[1]} of {match[2]}"
    if match := re.fullmatch(r"(\d+) trechos em (\d+) coleções", text):
        return f"{match[1]} excerpts in {match[2]} collections"
    if match := re.fullmatch(r"Serviço externo retornou HTTP (\d+). Verifique o acesso.", text):
        return f"External service returned HTTP {match[1]}. Check access."
    if match := re.fullmatch(r"Sincronização interrompida \((\w+)\). Consulte o log.", text):
        return f"Sync interrupted ({match[1]}). Check the log."
    if text.startswith("Plano #"):
        return text.replace("Plano #", "Plan #", 1)
    for suffix, translation in (("trechos", "excerpts"), ("publicados", "published"), ("para revisar", "to review")):
        if text.endswith(" " + suffix):
            return text.removesuffix(suffix) + translation
    if match := re.fullmatch(r"Reutilizando (\d+) análises válidas\.", text):
        return f"Reusing {match[1]} valid analyses."
    return {"consultando fontes": "checking sources", "finalizada": "finished"}.get(text, STATUS.get(text, text))


def error(detail):
    en = language.get() == "en-US"
    for code, pair in ERRORS.items():
        if detail in pair:
            return code, pair[en]
    if match := re.fullmatch(r"Ticket #(\d+) (?:não encontrado no|not found in) Azure DevOps\.", detail):
        message = "not found in" if en else "não encontrado no"
        return "TICKET_NOT_FOUND", f"Ticket #{match[1]} {message} Azure DevOps."
    if detail.startswith("Selecione apenas tipos elegíveis para produção"):
        return "INVALID_PRODUCTION_TYPE", detail.replace("Selecione apenas tipos elegíveis para produção", "Select eligible production types only") if en else detail
    if detail.startswith(("Could not reach Azure", "Azure DevOps returned")):
        return "AZURE_UNAVAILABLE", ERRORS["AZURE_UNAVAILABLE"][en]
    return "REQUEST_FAILED", ERRORS["REQUEST_FAILED"][en]


def install(app):
    app.add_middleware(LanguageMiddleware)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        if not request.url.path.startswith("/triage/"):
            from fastapi.exception_handlers import http_exception_handler
            return await http_exception_handler(request, exc)
        code, message = error(str(exc.detail))
        return JSONResponse({"code": code, "detail": message}, status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        from fastapi.exception_handlers import request_validation_exception_handler
        if not request.url.path.startswith("/triage/"):
            return await request_validation_exception_handler(request, exc)
        errors = []
        for item in exc.errors():
            field = str(item["loc"][-1]) if item["loc"] else "body"
            message = (f"Check the value of {field}." if language.get() == "en-US"
                       else f"Confira o valor de {field}.")
            errors.append(dict(loc=item["loc"], type=item["type"], msg=message))
        return JSONResponse({"code": "VALIDATION_ERROR", "detail": errors}, status_code=422)
