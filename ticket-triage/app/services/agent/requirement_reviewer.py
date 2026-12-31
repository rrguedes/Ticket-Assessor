"""Independent review of the complete proposal against the same sources."""

from collections.abc import Awaitable

from app.schemas.requirement_design import RequirementReviewInput, RequirementSet
from app.services.agent.requirement_recommender import _WRITING_RULES, generate_requirements
from app.services.interfaces import AgentInterface

_SYSTEM_PROMPT = """
Você é revisor independente de engenharia de requisitos ferroviários.
Confronte cada proposta de draft com context.sources. A proposta não é uma fonte.
Remova qualquer requisito que não trate diretamente do problema do título.
Rejeite obrigações baseadas só em DOC-*. Mantenha uma única ação por requisito.
Não confunda risco potencial com classificação safety confirmada.
Revise o conjunto quanto à necessidade, completude, consistência, rastreabilidade,
viabilidade e testabilidade. Preserve a intenção e as questões ainda em aberto.
Elimine duplicidades. Confira a separação entre função, atributos de qualidade,
safety e regras de negócio. Verifique se os critérios demonstram a obrigação e
se os métodos são suficientes. Não descarte riscos ou conflitos sem evidência.
Incorpore correções diretamente e devolva o conjunto final completo, inclusive
itens sem alterações. Não apresente parecer ou lista de melhorias.
""" + _WRITING_RULES


class RequirementReviewer(AgentInterface[RequirementReviewInput, Awaitable[RequirementSet]]):
    async def run_agent(self, value: RequirementReviewInput) -> RequirementSet:
        return await generate_requirements(_SYSTEM_PROMPT, value.model_dump(mode="json"), value.context)
