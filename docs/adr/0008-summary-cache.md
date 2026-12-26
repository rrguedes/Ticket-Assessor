# ADR-0008 — Reutilizar resumos e incorporar evidências visuais opcionais

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Resumir o mesmo defeito várias vezes consome inferência. Descrições normalizadas podem perder referências a imagens.

## Decisão

Usar cache persistente de resumos textuais com identidade do modelo, prompt e conteúdo. Quando habilitada, buscar a descrição original e tentar o resumo visual. Em falha visual, usar texto e sinalizar degradação para o planejamento incremental.

## Alternativas

Enviar todas as imagens sempre elevaria custo e exposição de dados. Usar somente texto perderia evidências visuais.

## Consequências

O fluxo visual depende do suporte do modelo. Uma mudança na configuração pode exigir novos resumos.

## Verificação

Verificar acerto de cache, mudança de conteúdo e falha do modelo visual.

## Referências

- [app/services/agent/ticket_summarizer_agent.py](../../ticket-triage/app/services/agent/ticket_summarizer_agent.py)
- [app/services/defect_summary_cache.py](../../ticket-triage/app/services/defect_summary_cache.py)
- [app/services/azure_devops.py](../../ticket-triage/app/services/azure_devops.py)
