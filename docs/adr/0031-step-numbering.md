# ADR-0031 — Numerar passos de teste em Python

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — A revisão de um teste falhou por numeração descontínua.
- **Substitui** — Nenhum. Complementa o [ADR-0015](0015-reviewed-proposals.md).

## Contexto

O modelo pode produzir índices inconsistentes mesmo quando a lista já define a ordem de execução.

## Decisão

Omitir a numeração nos esquemas de geração e revisão e nas propostas enviadas ao revisor. Na entrada de cada resposta, atribuir índices consecutivos a partir de 1 por caso, preservando a ordem da lista. Manter a validação final e o formato persistido.

## Alternativas

Repetir a inferência para corrigir índices aumentaria o custo e poderia alterar ações válidas.

## Consequências

A API e o histórico preservam o campo test_step. A ordem semântica ainda depende do gerador e do revisor.

## Verificação

Verificar os esquemas, a ordem, o reinício por caso e a rejeição de passos incompletos.

## Referências

[Schemas](../../ticket-triage/app/schemas/test_design.py) · [Testes](../../ticket-triage/tests/test_additional_coverage.py)
