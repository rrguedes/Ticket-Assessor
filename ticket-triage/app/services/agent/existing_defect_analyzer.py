"""Analyze retrieved Azure DevOps defects against the ticket under evaluation."""

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.services.agent.chat import chat_model
from app.services.interfaces import DefectAnalyzerInterface


class ExistingDefectAnalyzer(DefectAnalyzerInterface):
    async def analyze(self, ticket_text: str, defects: list[dict]) -> str:
        if not defects:
            return (
                "Nenhum defeito semelhante foi encontrado no índice. "
                "Isso não comprova que não exista um defeito relacionado."
            )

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
                    "Você analisa possíveis relações entre um work item e defeitos "
                    "históricos do Azure DevOps. Responda em português, de forma "
                    "concisa. Diferencie defeitos possivelmente iguais de defeitos "
                    "apenas relacionados. Explique evidências e diferenças com base "
                    "somente nos textos fornecidos. Similaridade de busca não prova "
                    "que seja duplicado; não invente causas, correções ou relações.",
                ),
                (
                    "human",
                    "Work item em avaliação:\n{ticket}\n\n"
                    "Defeitos recuperados:\n{defects}\n\n"
                    "Resuma quais parecem mais relacionados, por quê, e o que deve "
                    "ser verificado antes de concluir que são duplicados.",
                ),
            ]
        )
        chain = prompt | chat_model() | StrOutputParser()
        analysis = (
            await chain.ainvoke({"ticket": ticket_text, "defects": defect_context})
        ).strip()
        if not analysis:
            raise RuntimeError("O agente não retornou uma análise de defeitos.")
        return analysis
