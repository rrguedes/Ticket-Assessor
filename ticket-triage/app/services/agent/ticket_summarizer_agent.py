"""Agente que reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

from langchain_ollama import ChatOllama
from langchain.agents import create_agent

from app.config import get_settings
from app.services.interfaces import AgentInterface
from app.services.utils.ticket_utils import normalize_ticket, TicketData


class TicketSummarizerAgent(AgentInterface):
    """Reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

    def __init__(self) -> None:
        self._SYSTEM_PROMPT = (
            "Você é um Systems Engineer e Product Manager que trabalha no projeto de implantação do TMDS. "
            "Seu trabalho é analisar uma descrição longa de defeitos ou bugs de software do TMDS e transformá-los em versões menores que permitam que o ticket seja priorizado e analisado pelo time de desenvolvimento. "
            "O resumo deve conter uma descrição do defeito, o impacto, os passos para reproduzir o defeito, a versão do software, o ambiente e qualquer outra informação relevante. "
            "O resultado deve ser apresentado em um texto conciso de não mais do que 200 palavras. "
            "Você sempre deverá fornecer o resumo em português, mesmo que o ticket esteja em outro idioma. Nunca deixe de fornecer um resumo. "
            "Não crie informações que não estejam presentes no ticket. Se o ticket não contiver informações suficientes, forneça um resumo baseado apenas nas informações disponíveis."
        )

    def run_agent(self, ticket: TicketData) -> str:
        """Reduz o ticket em um resumo conciso."""
        settings = get_settings()
        model = (
            ChatOllama(
                model=settings.local_model_name,
                base_url=settings.local_models_base_url,
                reasoning=False,
                temperature=0,
            )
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
                        "content": f"Por favor, resuma:\n\n{ticket_text}",
                    }
                ]
            }
        )
        message = response["messages"][-1]
        summary = message.text.strip()
        if not summary:
            raise RuntimeError(
                "O modelo retornou uma resposta sem texto para o resumo."
            )
        return summary
