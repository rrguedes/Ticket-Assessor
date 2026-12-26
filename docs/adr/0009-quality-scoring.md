# ADR-0009 — Calcular a nota de qualidade a partir de evidências

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Notas atribuídas livremente pelo modelo são difíceis de comparar e explicar.

## Decisão

O agente extrai evidências do ticket. O Python valida consistência, calcula pontos, aplica limites e guarda a auditoria. QUALITY_VERSION identifica a versão do critério e do prompt exposta pela API. A cobertura é avaliada separadamente.

## Alternativas

Pedir diretamente uma nota ao modelo reduziria o código de cálculo e dificultaria auditar os critérios.

## Consequências

A nota pode ser explicada a partir dos achados. A extração das evidências continua sujeita à variabilidade da IA.

## Verificação

Comparar notas para achados idênticos e testar os limites quando faltam informações.

## Referências

- [app/services/agent/ticket_evaluator_agent.py](../../ticket-triage/app/services/agent/ticket_evaluator_agent.py)
- [app/main.py](../../ticket-triage/app/main.py)
- [frontend/src/features/evaluation/Result.tsx](../../ticket-triage/frontend/src/features/evaluation/Result.tsx)
