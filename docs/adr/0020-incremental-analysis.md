# ADR-0020 — Planejar a reutilização por dependência de cada análise

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

O ticket pode permanecer igual enquanto uma fonte recebe novas evidências. Uma indisponibilidade técnica também pode produzir um resultado incompleto.

## Decisão

Comparar a última avaliação aplicável com a revisão, o conteúdo e as assinaturas por consulta. A prévia usa a revisão e a execução confere o conteúdo. Invalidar a fonte inteira quando sua assinatura muda. Reutilizar resultados válidos, reprocessar falhas técnicas e preservar a versão anterior.

## Alternativas

Considerar apenas a revisão ignoraria mudanças nas fontes. Invalidar somente os candidatos antigos deixaria passar requisitos recém-criados.

## Consequências

A invalidação conservadora pode repetir análises sem impacto real. Registros legados sem assinaturas não são reutilizados. O Ollama fornece o digest local e modelos remotos dependem do nome configurado.

## Verificação

Testar mudanças de comentário, alteração isolada de requisito, falha transitória e sincronização sem mudança de conteúdo.

## Referências

- [app/services/analysis_versions.py](../../ticket-triage/app/services/analysis_versions.py)
- [app/services/analysis_planner.py](../../ticket-triage/app/services/analysis_planner.py)
- [tests/test_incremental.py](../../ticket-triage/tests/test_incremental.py)
- [docs/batches.md](../../ticket-triage/docs/batches.md)
