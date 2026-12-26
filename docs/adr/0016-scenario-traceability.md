# ADR-0016 — Analisar cenários e separar vínculos formais de inferências

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Um único ticket pode combinar vários comportamentos e escondê-los em um resultado agregado.

## Decisão

Gerar cenários sob demanda com referências ao ticket. Consultar requisitos e testes por cenário, combinar busca vetorial e BM25 por fusão de posições e distinguir relações formais do Azure de pares inferidos. Guardar relatório e revisões humanas para comparação e benchmark.

## Alternativas

Uma única consulta por ticket reduziria o número de buscas e poderia mascarar cobertura parcial.

## Consequências

O custo cresce com os cenários. Uma associação inferida precisa de confirmação. O relatório fica vinculado à avaliação que o originou.

## Verificação

Comparar resultados com revisões humanas e conferir a distinção entre vínculo genérico e verificação formal.

## Referências

- [app/services/scenario_service.py](../../ticket-triage/app/services/scenario_service.py)
- [app/services/agent/rag/hybrid.py](../../ticket-triage/app/services/agent/rag/hybrid.py)
- [app/services/scenario_benchmark.py](../../ticket-triage/app/services/scenario_benchmark.py)
- [docs/scenarios.md](../../ticket-triage/docs/scenarios.md)
