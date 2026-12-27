# ADR-0027 — Isolar falhas na validação dos defeitos comparados

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Divergência de IDs durante uma avaliação em lote.
- **Substitui** — Nenhum. Complementa os ADRs 0014 e 0020.

## Contexto

O modelo pode omitir, repetir ou inventar IDs. A exceção interrompia também a gravação das demais análises.

## Decisão

Exigir uma comparação por candidato e repetir uma vez com instruções explícitas se a resposta estruturada for inválida. Após duas falhas, devolver ausência de resultado ao serviço, preservar os candidatos e sinalizar a consulta para reprocessamento incremental.

## Alternativas

Substituir IDs pela posição poderia associar uma justificativa ao defeito errado. Rejeitar o ticket inteiro repetiria trabalho válido.

## Consequências

A segunda inferência tem custo. Uma comparação inválida fica identificada como falha técnica, distinta de uma busca sem candidatos.

## Verificação

Testar IDs trocados, duplicados, omitidos e recuperação na segunda tentativa. Verificar a gravação parcial e a lista de consultas a repetir.

## Referências

- [Agente](../../ticket-triage/app/services/agent/existing_defect_analyzer.py)
- [Serviço](../../ticket-triage/app/services/ticket_service.py)
