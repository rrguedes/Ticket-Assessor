"""Analyze retrieved Azure DevOps defects against the ticket under evaluation."""

from langchain_core.exceptions import OutputParserException
from pydantic import ValidationError
from langchain_core.prompts import ChatPromptTemplate

from app.schemas.ticket import DefectAnalysis
from app.services.agent.output_language import localize_prompt
from app.services.agent.chat import chat_model
from app.services.agent.context_budget import ContextBudgetError, fit_inputs
from app.services.interfaces import DefectAnalyzerInterface


class ExistingDefectAnalyzer(DefectAnalyzerInterface):
    async def analyze(self, ticket_text: str, defects: list[dict]) -> str | None:
        if not defects:
            return DefectAnalysis(
                analysis=[],
                conclusion=(
                    "Nenhum outro defeito semelhante foi encontrado no índice. "
                    "Isso não comprova que não exista um defeito relacionado."
                ),
            ).model_dump_json()

        defect_context = "\n\n".join(
            f"[{defect['project']} #{defect['defect_id']} | "
            f"{defect.get('title', '')} | estado={defect.get('state', 'N/A')}]\n"
            f"{defect['summary']}"
            for defect in defects
        )
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    localize_prompt(
                        "Você analisa possíveis relações entre um work item e defeitos "
                        "históricos do Azure DevOps. Compare o item apenas com os outros "
                        "defeitos listados. Nunca compare o item consigo mesmo. "
                        "Ignore tags administrativas como MSA, inclusive [MSA] nos títulos. "
                        "A presença, ausência ou coincidência dessas tags não indica "
                        "semelhança, diferença ou duplicidade. Não as cite na análise. "
                        "Responda em <language>, de forma "
                        "concisa. Diferencie defeitos possivelmente iguais de defeitos "
                        "apenas relacionados. Explique evidências e diferenças com base "
                        "somente nos textos fornecidos. Similaridade de busca não prova "
                        "que seja duplicado; não invente causas, correções ou relações. "
                        "Retorne JSON com chaves em inglês e valores em <language>. "
                        "Em analysis, inclua exatamente uma comparação por defeito listado. "
                        "Compare cada candidato exclusivamente com o work item em avaliação, "
                        "nunca com outro candidato. Não cite outros IDs em cada comparação. "
                        "Copie o ID numérico em defect_id. Classifique similarity como "
                        "Alta, Média ou Baixa. Em justification e differences, use uma "
                        "frase por campo e indique quando faltarem evidências. "
                        "Em conclusion, indique em até duas frases o que verificar."
                    ),
                ),
                (
                    "human",
                    "Work item em avaliação:\n{ticket}\n\n"
                    "Defeitos recuperados:\n{defects}\n\n"
                    "Resuma quais parecem mais relacionados, por quê, e o que deve "
                    "ser verificado antes de concluir que são duplicados.\nIDs obrigatórios em defect_id: {ids}. {retry}",
                ),
            ]
        )
        model = chat_model(
            temperature=0.2,
            ollama_options={
                "repeat_penalty": 1.15,
                "repeat_last_n": 128,
                "num_predict": 1024,
            },
        )
        chain = prompt | model.with_structured_output(DefectAnalysis, method="json_schema")
        expected = sorted(int(defect["defect_id"]) for defect in defects)
        inputs = dict(ticket=ticket_text, defects=defect_context, ids=", ".join(map(str, expected)))
        for retry in ("", "Refaça a análise. Use todos os IDs obrigatórios uma única vez, "
                          "inclusive para similaridade baixa. Não inclua nenhum outro ID."):
            try:
                prepared = await fit_inputs(model, prompt, {**inputs, "retry": retry}, "ticket")
                result = await chain.ainvoke(prepared)
            except ContextBudgetError:
                return None
            except (ValidationError, OutputParserException):
                continue
            if result is not None and sorted(item.defect_id for item in result.analysis) == expected:
                return result.model_dump_json()
        return None
