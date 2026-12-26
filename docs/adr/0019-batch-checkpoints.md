# ADR-0019 — Salvar o progresso do lote por ticket

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Em lotes longos, uma interrupção entre a avaliação e a atualização do progresso poderia duplicar resultados.

## Decisão

Reutilizar o serviço de avaliação individual. Processar um ticket por vez e confirmar a avaliação e seu resultado no lote na mesma transação. Aplicar pausa e cancelamento entre tickets. Retomar a partir dos itens sem resultado e permitir reprocessamento das falhas.

## Alternativas

Uma transação para o lote inteiro manteria recursos ocupados durante as inferências e adiaria o acesso a resultados parciais.

## Consequências

Uma inferência interrompida pode se repetir. O resultado confirmado permanece associado ao lote. O limite atual é de 500 tickets por execução.

## Verificação

Simular interrupção, pausa, cancelamento e rollback de uma avaliação fora do projeto.

## Referências

- [app/services/batch_analysis.py](../../ticket-triage/app/services/batch_analysis.py)
- [app/services/batch_repository.py](../../ticket-triage/app/services/batch_repository.py)
- [tests/test_batches.py](../../ticket-triage/tests/test_batches.py)
- [docs/batches.md](../../ticket-triage/docs/batches.md)
