# ADR-0006 — Delimitar consultas do Azure DevOps por organização e projeto

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Os tipos e caminhos disponíveis variam entre projetos. Um ID informado pelo usuário precisa ser conferido no projeto ativo.

## Decisão

Usar a configuração do ambiente para selecionar organização e projeto. Consultar o Azure em leitura, aplicar filtros WIQL e revalidar a seleção antes do lote. Usar o escopo da organização e do projeto nas filas e no planejamento incremental.

## Alternativas

Fixar caminhos de um projeto Azure DevOps nas consultas impediria reutilizá-las em outros projetos.

## Consequências

A seleção depende do Azure disponível. O projeto ativo, os índices e os planos precisam estar alinhados. Registros legados podem não identificar a organização.

## Verificação

Testar IDs de outro projeto, isolamento da fila e filtros com apóstrofos.

## Referências

- [app/services/azure_devops.py](../../ticket-triage/app/services/azure_devops.py)
- [app/services/batch_query.py](../../ticket-triage/app/services/batch_query.py)
- [app/services/job_repository.py](../../ticket-triage/app/services/job_repository.py)
- [tests/test_batches.py](../../ticket-triage/tests/test_batches.py)
