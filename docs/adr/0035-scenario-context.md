# ADR-0035 — Limitar o contexto da separação de cenários

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — O separador enviava todos os eventos numerados ao Ollama.
- **Substitui** — Nenhum. Complementa o [ADR-0033](0033-proposal-context.md).

## Contexto

A separação parte do ticket original. As referências numéricas precisam apontar para os trechos efetivamente apresentados ao modelo.

## Decisão

Aplicar o orçamento compartilhado ao texto bruto, medindo as instruções, os trechos numerados e o glossário. Numerar apenas trechos do ticket. Manter os avisos de omissão sem número e resolver as citações pela lista final.

## Alternativas

Compactar o texto já numerado prejudica a detecção dos eventos. Usar o resumo perde a citação direta.

## Consequências

Eventos omitidos ficam indisponíveis para citação. Entradas ainda excessivas retornam erro de contexto antes da inferência. Cenários já salvos permanecem no histórico.

## Verificação

Testar referências após omissões, custo do glossário e recusa de texto excessivo sem logs.

## Referências

[Separador](../../ticket-triage/app/services/agent/scenario_splitter.py) · [Testes](../../ticket-triage/tests/test_scenarios.py)
