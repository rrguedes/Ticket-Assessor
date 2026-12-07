"""Agente que reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

from langchain_core.output_parsers import PydanticOutputParser, StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from pydantic import SecretStr

from app.config import get_settings
from app.services.interfaces import AgentInterface
from app.services.openai_service import OpenAITicketEvaluator
from app.services.utils.ticket_utils import normalize_ticket, TicketData


class TicketSummarizerAgent(AgentInterface):
    """Reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

    def __init__(self) -> None:
        self._SYSTEM_PROMPT = (
            "Você é um agente de resumo de tickets do Azure DevOps. "
            "Sua tarefa é reduzir o ticket em um resumo conciso, mantendo as informações essenciais."
        )

    def run_agent(self, ticket: TicketData) -> str:
        """Reduz o ticket em um resumo conciso."""
        settings = get_settings()
        base_url = settings.local_models_base_url if settings.use_local_models else None
        model = (
            f"ollama:{settings.local_model_name}"
            if settings.use_local_models
            else f"openai:{settings.openai_model}"
        )
        agent = create_agent(model=model, tools=[], system_prompt=self._SYSTEM_PROMPT)

        ticket_text = normalize_ticket(ticket)
        response = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": f"Por favor, resuma o seguinte ticket do Azure DevOps:\n\n{ticket_text}",
                    }
                ]
            }
        )
        return response.content.strip()
