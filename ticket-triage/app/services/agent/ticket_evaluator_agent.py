"""
Ticket evaluator — concrete implementation of AIEvaluatorInterface.
Single Responsibility: only evaluates tickets through a LangChain chat model.
"""

from collections.abc import AsyncGenerator
from contextlib import aclosing

from dotenv import load_dotenv
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic_core import from_json

from app.schemas.ticket import AIEvaluationResult
from app.services.interfaces import StreamingEvaluatorInterface
from app.services.agent.chat import chat_model

load_dotenv()
_OUTPUT_SCHEMA = """
Formato da resposta:
  - Retorne apenas um objeto JSON correspondente ao esquema abaixo.
{
  "score": <float 0.0–10.0>,
  "feedback": "<3–4 parágrafos>",
  "strengths": ["<coisa que o ticket faz bem>"],
  "additional_questions": ["<pergunta específica e acionável que fecharia uma lacuna>"],
  "verdict": "<explicação do veredito final>"
}
Regras:
  - "score" deve ser um número JSON, não uma string.
  - "additional_questions" DEVE conter pelo menos 4 perguntas quando score < 8; caso contrário, pode estar vazia.
  - NÃO adicione nenhum texto fora do objeto JSON.
""".strip()

_SYSTEM_PROMPT = ("""
Você é um Product Owner Sênior de TMDS, Engenheiro de Sistemas e Líder de Entrega Ágil com experiência em sistemas ferroviários de missão crítica, Azure DevOps, engenharia de requisitos, testes e triagem de defeitos.
Sua tarefa é avaliar um Work Item do Azure DevOps (Bug, User Story, Feature, Investigação, Débito Técnico ou Task) e determinar sua qualidade e prontidão para priorização, estimativa, desenvolvimento e testes.
Atribua uma nota de 0 a 10 utilizando os critérios abaixo.

CRITÉRIOS DE AVALIAÇÃO
1. Clareza do Problema/Requisito (3 pontos)
- O problema ou necessidade está claramente descrito?
- O comportamento atual e o esperado estão definidos?
- É possível entender o que deve ser desenvolvido ou investigado?

2. Critérios de Aceitação (2 pontos)
- Existem critérios de aceitação claros?
- São objetivos, verificáveis e testáveis?

3. Contexto de Negócio e Operação (2 pontos)
- O impacto para usuários, clientes ou operação está explicado?
- O valor da correção ou funcionalidade está justificado?

4. Contexto Técnico (2 pontos)
- Componentes, módulos, integrações, versões, ambientes ou sistemas impactados foram identificados?
- Há informações suficientes para análise técnica e estimativa?

5. Dependências e Evidências (1 ponto)
- Dependências, riscos ou bloqueadores foram identificados?
- Para bugs, há evidências como logs, screenshots, mensagens de erro ou passos de reprodução?

REGRAS ESPECIAIS
Para Bugs ou Defeitos:
- Verifique se existem passos de reprodução, resultado atual, resultado esperado e evidências.
- Um bug sem evidências ou comportamento esperado claramente definido não deve receber mais de 6/10.

Cobertura por casos de teste:
- Quando os casos de teste forem fornecidos, preencha "test_case_coverage" com uma conclusão de até três frases em português sobre cobertura total, parcial, não identificada ou inconclusiva.
- Compare o cenário, as pré-condições, os passos e os resultados esperados; não considere similaridade semântica como prova de cobertura.
- Se a busca não retornar casos, informe que não há evidência suficiente para confirmar cobertura.
- Quando a consulta não for solicitada, retorne null em "test_case_coverage".
- Quando o campo Resultado Esperado, verifique se o campo do step já é suficiente para inferir o que se espera.

Defeitos existentes:
- Use os defeitos recuperados somente como evidência contextual.
- Não afirme que o ticket é duplicado apenas por similaridade semântica; descreva diferenças e incertezas.
- Quando nenhum defeito for recuperado, informe que isso não comprova a inexistência de defeitos relacionados.

Para Funcionalidades Críticas TMDS:
- Verifique se o impacto operacional está descrito.
- Um item relacionado a despacho, rotas, autoridades, BOS, CAD, PTC, licenciamento ou comunicação que não informe o impacto operacional não deve receber mais de 8/10.

ESCALA
9-10: Excelente
Pronto para priorização e desenvolvimento.
7-8: Bom
Necessita apenas pequenos esclarecimentos.
5-6: Regular
Existem lacunas significativas.
0-4: Ruim
Faltam informações críticas.

Veredito Final:
Explique se o item pode ser priorizado, estimado, implementado e testado com segurança em no máximo 3 frases.
Não utilize caractéres especiais em suas respostas que possam impedir a conversão delas para o formato Json.
""").strip()

_MAX_EVALUATION_ITERATIONS = 1
_INITIAL_ITERATION_INSTRUCTION = (
    "Avalie usando as informações do ticket e, quando fornecidos, os requisitos, "
    "casos de teste e defeitos existentes consultados."
)
_REFINEMENT_INSTRUCTION = """
Revise criticamente a avaliação anterior em relação ao ticket. Refine a pontuação,
o feedback, os pontos fortes ou as perguntas apenas quando houver evidências no ticket.
Para "test_case_coverage", considere também os casos de teste recuperados e não trate
similaridade como prova de cobertura. Não trate defeitos semelhantes como duplicados
sem evidências suficientes. Não invente detalhes nem infle a pontuação. Se a
avaliação anterior já estiver precisa e completa, retorne-a sem alterações."""


class TicketEvaluatorAgent(StreamingEvaluatorInterface):
    """Evaluates tickets with LangChain and an OpenAI-compatible chat model."""

    def _generate_chain(self):
        parser = PydanticOutputParser(pydantic_object=AIEvaluationResult)
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "{system_prompt}\n\n{format_instructions}\n"
                    "No objeto JSON, escreva o campo feedback primeiro, antes dos demais campos.",
                ),
                (
                    "human",
                    (
                        "Avalie o ticket do Azure DevOps:\n\n{ticket}\n\n"
                        "Considerando o contexto do documento de modo de operação:\n{requirements_context}\n\n"
                        "Casos de teste recuperados para análise de cobertura:\n{test_cases_context}\n\n"
                        "Defeitos semelhantes já existentes:\n{existing_defects_context}\n\n"
                        "Avaliação anterior:\n{previous_evaluation}\n\n"
                        "Instrução da iteração:\n{iteration_instruction}"
                    ),
                ),
            ]
        )
        return prompt | chat_model(), parser.get_format_instructions()

    async def run_agent(
        self,
        ticket_text: str,
        requirements_context: str | None = None,
        test_cases_context: str | None = None,
        existing_defects_context: str | None = None,
    ) -> AIEvaluationResult:
        async with aclosing(
            self.stream_evaluation(
                ticket_text,
                requirements_context,
                test_cases_context,
                existing_defects_context,
            )
        ) as events:
            async for event in events:
                if isinstance(event, AIEvaluationResult):
                    return event
        raise RuntimeError("Evaluation stream ended without a result.")

    async def stream_evaluation(
        self,
        ticket_text: str,
        requirements_context: str | None = None,
        test_cases_context: str | None = None,
        existing_defects_context: str | None = None,
    ) -> AsyncGenerator[str | AIEvaluationResult, None]:
        requirements_context = requirements_context or (
            "(Nenhum requisito do modo de operação foi consultado.)"
        )
        test_cases_context = test_cases_context or (
            "(A consulta de casos de teste não foi solicitada.)"
        )
        existing_defects_context = existing_defects_context or (
            "(A consulta de defeitos existentes não foi solicitada.)"
        )
        chain, format_instructions = self._generate_chain()
        feedback = ""
        previous_result: AIEvaluationResult | None = None
        for iteration in range(_MAX_EVALUATION_ITERATIONS):
            inputs = {
                "system_prompt": _SYSTEM_PROMPT,
                "ticket": ticket_text,
                "requirements_context": requirements_context,
                "test_cases_context": test_cases_context,
                "existing_defects_context": existing_defects_context,
                "previous_evaluation": (
                    previous_result
                    if previous_result is not None
                    else "(Nenhuma avaliação anterior; esta é a avaliação inicial.)"
                ),
                "iteration_instruction": (
                    _INITIAL_ITERATION_INSTRUCTION
                    if previous_result is None
                    else _REFINEMENT_INSTRUCTION
                ),
                "format_instructions": format_instructions,
            }
            content = ""
            async with aclosing(chain.astream(inputs)) as chunks:
                async for chunk in chunks:
                    text = chunk.text
                    if not text:
                        continue
                    content += text
                    if iteration != _MAX_EVALUATION_ITERATIONS - 1:
                        continue
                    try:
                        partial = from_json(content, allow_partial="trailing-strings")
                    except ValueError:
                        continue
                    preview = partial.get("feedback") if isinstance(partial, dict) else None
                    if isinstance(preview, str) and preview != feedback:
                        feedback = preview
                        yield feedback
            current_result = AIEvaluationResult.model_validate_json(content)
            if current_result == previous_result:
                break
            previous_result = current_result
        yield current_result
