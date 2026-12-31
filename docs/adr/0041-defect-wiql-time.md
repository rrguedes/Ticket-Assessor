# ADR-0041 — Preservar o horário na consulta incremental de defeitos

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — HTTP 400 reproduzido na sincronização incremental do RUMO.
- **Substitui** — Nenhum. Complementa o [ADR-0006](0006-azure-scope.md).

## Contexto

O sincronizador grava o início da execução em UTC e usa esse instante como
limite inferior inclusivo de ChangedDate. O Azure rejeita horários quando
a consulta WIQL usa precisão de data.

## Decisão

Solicitar `timePrecision=true` nas consultas incrementais de defeitos, em todas
as páginas. Preservar o instante gravado e a precisão padrão nas demais consultas.

## Alternativas

Truncar o instante para a data repetiria a leitura de itens do mesmo dia.
Mudar a precisão por padrão afetaria filtros de outras funcionalidades.

## Consequências

Os pontos de sincronização existentes continuam válidos. Não há migração
nem necessidade de reconstruir o índice.

## Verificação

Conferir o parâmetro em páginas sucessivas e repetir as duas consultas de leitura.

## Referências

[Sincronização](../../ticket-triage/app/services/defect_index_sync.py) ·
[Testes WIQL](../../ticket-triage/tests/test_azure_devops.py)
