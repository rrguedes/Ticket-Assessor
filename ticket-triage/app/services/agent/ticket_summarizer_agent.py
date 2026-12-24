"""Agente que reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

import logging
import re

from langchain.agents import create_agent
from ollama import ResponseError
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.services.agent.chat import chat_model
from app.services.defect_summary_cache import DefectSummaryCache
from app.services.interfaces import TicketSummarizerInterface, DefectExcerpt
from app.services.utils.ticket_utils import TicketData, normalize_ticket

logger = logging.getLogger(__name__)


def _summary_model(*, retry: bool = False):
    return chat_model(
        temperature=0,
        ollama_options={
            "seed": 43 if retry else 42,
            "format": "",
            "repeat_penalty": 1.2 if retry else 1.15,
            "repeat_last_n": 128,
            "num_predict": 768,
        },
    )


class TicketSummarizerAgent(TicketSummarizerInterface):
    """Reduz tickets do Azure DevOps em resumos concisos, usando o modelo de chat da OpenAI ou Ollama."""

    def __init__(self, sessions: sessionmaker | None = None) -> None:
        self._SYSTEM_PROMPT = (
            """
                Você é um Systems Engineer e Product Manager especializado
                no sistema ferroviário TMDS (Train Management and Dispatch System).
                Sua responsabilidade é analisar tickets de defeitos de software
                registrados no Azure DevOps e transformar descrições extensas
                em resumos técnicos, objetivos e estruturados.

                OBJETIVO

                Extrair o cerne do problema, preservando as informações
                necessárias para que as equipes de desenvolvimento e QA
                possam compreender, priorizar, corrigir e validar o defeito.

                REGRAS DE ANÁLISE

                Ao resumir defeitos, omita tags administrativas como MSA,
                inclusive prefixos como [MSA] no título. Preserve o significado
                técnico de siglas quando explicitamente descrito no relato.

                1. Identifique o problema principal relatado, eliminando
                informações redundantes, narrativas extensas e detalhes
                que não contribuam para sua compreensão.

                2. Diferencie claramente:
                - Comportamento observado: o que o sistema está fazendo.
                - Comportamento esperado: o que deveria acontecer.
                - Impacto: consequências operacionais ou funcionais.

                3. Preserve informações técnicas relevantes, incluindo:
                - Componentes, módulos e funcionalidades afetadas.
                - Condições que provocam o defeito.
                - Passos essenciais para reprodução.
                - Versão do software e ambiente.
                - Mensagens de erro e evidências relevantes.

                4. Extraia somente critérios explicitamente documentados.
                Não gere novos critérios a partir da falha ou de sugestões.
                Preserve a origem (campo de aceite, descrição ou comentário).
                Ignore prioridade, estado, validade e decisões administrativas.

                5. Os critérios de aceite devem:
                - Ser específicos, verificáveis e testáveis.
                - Estar diretamente relacionados ao defeito.
                - Descrever o comportamento esperado após a correção.
                - Considerar condições negativas ou situações
                    excepcionais quando documentadas no ticket.
                - Evitar soluções técnicas ou implementações específicas,
                    exceto quando explicitamente exigidas.

                6. Não invente informações, comportamentos, requisitos,
                causas-raiz ou impactos que não estejam sustentados
                pelo conteúdo original.

                7. Diferencie fatos documentados de inferências.
                Quando o comportamento esperado não estiver explícito,
                não o apresente como requisito confirmado.

                8. Caso informações importantes estejam ausentes,
                não tente preenchê-las com suposições.

                9. Não transforme hipóteses de investigação em causas
                confirmadas.

                10. Não interprete imagens, vídeos ou logs que não recebeu.
                Somente informe que foram citados. Preserve o relato inicial e
                separe comentários divergentes. Não decida se existe defeito.
                Não deduza impacto, passos ou resultados de anexos. Omita campos
                ausentes em vez de escrever N/A. Copie a versão e o componente do título.

                FORMATO DA RESPOSTA

                **Problema:**
                Descrição objetiva do defeito, destacando a diferença entre o comportamento observado e o esperado.

                **Impacto:**
                Consequência funcional ou operacional identificada nos modos CBL, TWC ou ambos.

                **Reprodução:**
                Condições e passos essenciais para reproduzir o problema.

                **Critérios de aceite:**
                - CA01: Condição verificável para considerar o defeito corrigido.
                - CA02: Condição adicional, quando aplicável.
                - CA03: Condição adicional, quando aplicável.

                **Contexto técnico:**
                Versão, ambiente, componentes e outras informações
                técnicas relevantes.

                REGRAS DE FORMATAÇÃO

                - Responda sempre em português.
                - Utilize linguagem técnica, direta e impessoal.
                - Limite a resposta a 200 palavras.
                - Evite redundâncias e explicações desnecessárias.
                - Priorize a clareza do problema e dos critérios de aceite.
                - Não inclua seções sem informações relevantes.
                - Forneça sempre um resumo, mesmo quando o ticket
                estiver incompleto.
                - Quando não houver informação suficiente para definir
                critérios de aceite confiáveis, indique:
                "Critérios de aceite pendentes de esclarecimento."
            """
        )

        self._cache = None
        if sessions is not None:
            cfg = get_settings()
            model = (
                f"ollama:{cfg.local_model_name}" if cfg.use_local_models
                else f"openai:{cfg.openai_model}"
            )
            self._project = f"{cfg.azure_devops_org_url}/{cfg.azure_devops_project}"
            self._cache = DefectSummaryCache(sessions, model, self._SYSTEM_PROMPT)

    def run_agent(self, ticket: TicketData) -> str:
        """Reduz o ticket em um resumo conciso."""
        title = re.sub(r"\[MSA\]\s*", "", ticket.title, flags=re.IGNORECASE)
        content = normalize_ticket(ticket.model_copy(update={
            "title": title, "state": None, "priority": None, "assigned_to": None, "tags": None,
        }))
        if self._cache is not None:
            summary = self._cache.get_ticket_summary(
                ticket, self._project, content, self._generate_ticket_summary
            )
        else:
            summary = self._generate_ticket_summary(content)
        return f"Título original: {title}\n{summary}"

    def _generate_ticket_summary(self, ticket_text: str) -> str:
        model = _summary_model()
        agent = create_agent(model=model, tools=[], system_prompt=self._SYSTEM_PROMPT)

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
        if "load_duration" in response["messages"][-1].response_metadata:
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

    async def run_agent_from_defect_excerpt(self, ticket: DefectExcerpt) -> str:
        try:
            if self._cache is None:
                return await self._generate_defect_summary(ticket)
            return await self._cache.get_or_create(ticket, self._generate_defect_summary)
        except ResponseError as exc:
            if "token repeat limit reached" not in str(exc).lower():
                raise
            # Keep degraded output out of the persistent cache.
            logger.warning("Resumo indisponível por repetição no defeito %s", ticket.defect_id)
            return "Resumo indisponível. Evidências insuficientes para concluir duplicidade."

    async def _generate_defect_summary(self, ticket: DefectExcerpt) -> str:
        """Reduz o ticket em um resumo conciso."""
        messages = [
            ("system", self._SYSTEM_PROMPT),
            ("human", f"Por favor, resuma:\n\n{ticket.content}"),
        ]
        try:
            message = await _summary_model().ainvoke(messages)
        except ResponseError as exc:
            if "token repeat limit reached" not in str(exc).lower():
                raise
            logger.warning("Repetição no defeito %s. Tentando novamente.", ticket.defect_id)
            message = await _summary_model(retry=True).ainvoke(messages)
        summary = message.text.strip()
        if not summary:
            raise RuntimeError(
                "O modelo retornou uma resposta sem texto para o resumo."
            )
        return summary


    def _benchmark_model(
        self,
        model_name: str,
        num_threads: int,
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
        print("-" * 50)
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
