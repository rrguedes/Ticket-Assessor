# ADR-0005 — Transmitir a avaliação individual por NDJSON

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

A inferência pode levar tempo e o usuário precisa acompanhar etapas e interromper a espera.

## Decisão

Compartilhar a execução entre a resposta convencional e o fluxo NDJSON. Transmitir estado, prévia e resultado final. Abrir a sessão de banco dentro do gerador e cancelar a leitura pelo AbortController no navegador.

## Alternativas

Uma única resposta ao fim da requisição não permite visualizar a prévia durante a geração.

## Consequências

O cliente precisa lidar com linhas fragmentadas e erros no fluxo. Cancelar a leitura não garante reversão de uma gravação já concluída.

## Verificação

Simular fragmentação, falha e cancelamento no navegador. Conferir que o resultado final corresponde à avaliação salva.

## Referências

- [app/api/routes/tickets.py](../../ticket-triage/app/api/routes/tickets.py)
- [frontend/src/services/api.ts](../../ticket-triage/frontend/src/services/api.ts)
- [frontend/src/features/evaluation/useEvaluation.ts](../../ticket-triage/frontend/src/features/evaluation/useEvaluation.ts)
