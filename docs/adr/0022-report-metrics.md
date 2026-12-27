# ADR-0022 — Separar unidades e denominadores de cobertura

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Fase 3 aprovada para implementação.
- **Substitui** — Nenhum.

## Contexto

Avaliações, cenários e pares de rastreabilidade têm granularidades diferentes.

## Decisão

Calcular no backend. Excluir inconclusivos, erros e ausências de análise dos denominadores conclusivos. Usar apenas cenários para a matriz e pares conhecidos para vínculos formais.

## Alternativas

Projetar cobertura do ticket em cada cenário mascara lacunas.

## Consequências

Os totais podem ter denominadores diferentes, apresentados junto aos indicadores.

## Verificação

Testar denominadores vazios e revisão humana por cenário.

## Referências

[Implementação](../../ticket-triage/app/services/report_metrics.py)
