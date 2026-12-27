# ADR-0025 — Ordenar lacunas por regras determinísticas

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Fase 3 aprovada para implementação.
- **Substitui** — Nenhum.

## Contexto

Recomendações devem ser explicáveis.

## Decisão

Dar prioridade alta a duas ausências simultâneas, média a uma ausência e baixa às demais lacunas parciais ou de vínculo. Permitir configurar os rótulos de prioridade.

## Alternativas

Delegar a prioridade ao modelo dificultaria a reprodução.

## Consequências

A ordem orienta triagem e não determina a severidade do defeito.

## Verificação

Testar ausências, parciais e evidência insuficiente.

## Referências

[Implementação](../../ticket-triage/app/services/report_metrics.py)
