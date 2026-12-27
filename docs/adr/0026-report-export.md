# ADR-0026 — Exportar a mesma seleção em CSV e Excel

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Fase 3 aprovada para implementação.
- **Substitui** — Nenhum.

## Contexto

Analistas precisam conferir o relatório fora da interface.

## Decisão

Reutilizar a consulta filtrada. Gerar CSV e planilha em memória com XlsxWriter e impedir interpretação de campos externos como fórmulas.

## Alternativas

Duplicar agregações no cliente introduziria divergências.

## Consequências

A exportação exige memória proporcional ao resultado e cuidados com o arquivo local.

## Verificação

Abrir o pacote XLSX e testar entradas iniciadas por sinais de fórmula.

## Referências

[Implementação](../../ticket-triage/app/services/report_export.py)
