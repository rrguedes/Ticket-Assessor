# ADR-0021 — Consolidar avaliações por projeto e execução

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Fase 3 aprovada para implementação.
- **Substitui** — Nenhum.

## Contexto

Relatórios precisam combinar origens sem perder a avaliação exata de um lote.

## Decisão

Consultar PostgreSQL por escopo. Capturar metadados do Azure no ticket. Selecionar a última avaliação do período por ticket ou todas na visão histórica. Lotes usam IDs gravados, inclusive reutilizações.

## Alternativas

Recalcular no Azure mudaria o passado e exigiria acesso externo.

## Consequências

Registros sem escopo verificável ficam fora da consolidação geral. A leitura dispensa inferência.

## Verificação

Verificar isolamento e duas avaliações do mesmo ticket.

## Referências

[Implementação](../../ticket-triage/app/services/reports.py)
