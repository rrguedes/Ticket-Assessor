# ADR-0024 — Versionar cenários em lote

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Fase 3 aprovada para implementação.
- **Substitui** — Nenhum.

## Contexto

A matriz exige cenários de avaliações individuais e de lotes.

## Decisão

Oferecer cenários como consulta explícita com requisitos e testes. Versionar os dois índices, modelo, glossário e código de análise. Guardar o relatório na avaliação.

## Alternativas

Analisar ao abrir o relatório consumiria inferência sem ação explícita.

## Consequências

Vínculos externos alterados isoladamente exigem execução completa.

## Verificação

Testar dependências e reaproveitamento.

## Referências

[Implementação](../../ticket-triage/app/services/analysis_versions.py)
