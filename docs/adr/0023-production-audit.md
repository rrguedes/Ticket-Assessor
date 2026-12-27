# ADR-0023 — Auditar presença em produção separadamente

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Fase 3 aprovada para implementação.
- **Substitui** — Nenhum.

## Contexto

O campo booleano pode divergir da descrição e estar ausente em Defects.

## Decisão

Executar auditoria explícita por lote sem avaliar qualidade. Exigir citação literal para evidência textual. Preservar campo, inferência e decisão humana local por versão. Usar criação em UTC e contar tickets únicos por modo e no consolidado.

## Alternativas

Buscar apenas a palavra produção confunde negações e hipóteses.

## Consequências

Presença não comprova descoberta após entrega. Uma associação multimodo não pode ser somada para obter o total.

## Verificação

Testar conflitos, ausência do campo, citações e multimodo.

## Referências

[Implementação](../../ticket-triage/app/services/production.py)
