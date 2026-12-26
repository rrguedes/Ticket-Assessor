# ADR-0017 — Reutilizar termos publicados por organização e projeto

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Siglas e expressões locais reduzem a precisão das buscas e podem ter sentidos diferentes conforme o projeto.

## Decisão

Separar propostas de IA do conteúdo publicado. Permitir revisão humana e dar precedência ao termo do projeto sobre o global. Usar o vocabulário efetivo na expansão de consultas e no contexto dos agentes. Versionar as definições publicadas.

## Alternativas

Publicar automaticamente termos inferidos propagaria interpretações ainda não verificadas.

## Consequências

Rascunhos podem evoluir sem afetar as análises. Uma alteração publicada pode invalidar avaliações anteriores.

## Verificação

Verificar precedência, obsolescência e estabilidade da versão ao editar rascunhos.

## Referências

- [app/services/glossary_service.py](../../ticket-triage/app/services/glossary_service.py)
- [app/services/glossary_repository.py](../../ticket-triage/app/services/glossary_repository.py)
- [docs/glossary.md](../../ticket-triage/docs/glossary.md)
