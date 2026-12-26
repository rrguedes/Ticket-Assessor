# ADR-0018 — Coordenar tarefas de conhecimento e lotes pelo PostgreSQL

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Sincronizações e inferências longas precisam continuar após o fechamento do navegador e disputar recursos locais de forma previsível.

## Decisão

Persistir tarefas em background_jobs. Iniciar o worker com a API e usar um bloqueio consultivo do PostgreSQL durante o processamento. Dar preferência às sincronizações pendentes entre tickets. O agendamento da Central de Conhecimento usa a configuração persistida.

## Alternativas

Uma fila externa permitiria escalar consumidores e exigiria outro serviço operacional. Uma fila em memória perderia o progresso ao reiniciar.

## Consequências

A fila depende de uma API ativa e o processamento compartilhado é serial. Scripts manuais de sincronização não participam desse bloqueio.

## Verificação

Testar exclusão entre workers, isolamento por tipo de tarefa e recuperação após interrupção.

## Referências

- [app/services/job_worker.py](../../ticket-triage/app/services/job_worker.py)
- [app/services/job_repository.py](../../ticket-triage/app/services/job_repository.py)
- [app/services/knowledge_sync.py](../../ticket-triage/app/services/knowledge_sync.py)
- [docs/knowledge.md](../../ticket-triage/docs/knowledge.md)
