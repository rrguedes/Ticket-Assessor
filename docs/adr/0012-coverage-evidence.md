# ADR-0012 — Validar a cobertura de requisitos com evidências recuperadas

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

A proximidade semântica pode trazer requisitos do mesmo produto que tratam de outro comportamento.

## Decisão

Validar os IDs citados pelo modelo contra os candidatos apresentados e extrair a evidência do conteúdo recuperado. Exigir coerência entre classificação, correspondências e lacunas. Manter separadas a consulta a PDFs e a cobertura de work items.

## Alternativas

Usar diretamente a distância vetorial como indicador de cobertura confundiria semelhança e comprovação.

## Consequências

O resultado descreve a evidência consultada. Uma busca incompleta pode deixar de encontrar um requisito existente.

## Verificação

Testar IDs inventados, duplicatas, lacunas ausentes e citações recuperadas.

## Referências

- [app/services/agent/requirement_coverage_analyzer.py](../../ticket-triage/app/services/agent/requirement_coverage_analyzer.py)
- [app/schemas/requirement_coverage.py](../../ticket-triage/app/schemas/requirement_coverage.py)
- [tests/test_requirement_coverage.py](../../ticket-triage/tests/test_requirement_coverage.py)
