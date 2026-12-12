"""Agente que reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

from app.services.interfaces import AgentInterface
from app.services.utils.ticket_utils import normalize_ticket, TicketData
from app.services.agent.chat import chat_model
from langchain.agents import create_agent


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
        model = chat_model()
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
        self._benchmark_model(
            model_name=model if isinstance(model, str) else model.model,
            num_threads=model.num_threads if hasattr(model, "num_threads") else -1,
            num_ctx=model.num_ctx if hasattr(model, "num_ctx") else 4096,
            reasoning=model.reasoning if hasattr(model, "reasoning") else False,
            response=response,
        )
        message = response["messages"][-1]
        summary = message.text.strip()
        if not summary:
            raise RuntimeError(
                "O modelo retornou uma resposta sem texto para o resumo."
            )
        return summary

    def _benchmark_model(
        self,
        model_name: str,
        num_threads,
        num_ctx: int,
        reasoning: bool,
        response: dict,
    ) -> None:
        ai_message = response["messages"][-1]
        metadada = (
            ai_message.response_metadata
            if hasattr(ai_message, "response_metadata")
            else {}
        )
        """Apresenta informações de benchmark do modelo para o agente de sumarização."""
        print("Benchmark Model:", model_name)
        print("Num Threads:", num_threads)
        print("Num Context:", num_ctx)
        print("Reasoning:", reasoning)
        print(f"-" * 50)
        print(
            "Load Duration:", int(metadada.get("load_duration", "N/A")) / 1e9, "seconds"
        )
        print(
            "Prompt Eval Duration:",
            int(metadada.get("prompt_eval_duration", "N/A")) / 1e9,
            "seconds",
        )
        print(
            "Eval Duration:", int(metadada.get("eval_duration", "N/A")) / 1e9, "seconds"
        )
        print(
            "Total Duration:",
            int(metadada.get("total_duration", "N/A")) / 1e9,
            "seconds",
        )
        print("Eval Counts:", metadada.get("eval_count", "N/A"))
