# ADR-0040 — Preservar o idioma de execução dos lotes e da avaliação de qualidade

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Continuidade do idioma na análise em segundo plano.
- **Substitui** — Nenhum. Complementa o [ADR-0038](0038-backend-i18n.md).

## Contexto

O trabalhador de lotes executa fora da requisição HTTP. Um lote pode ser retomado por alguém com outra preferência de idioma. Uma avaliação incremental também pode reutilizar um veredito já persistido.

## Decisão

Gravar `analysis_language` no JSON do lote na criação. Ativar o idioma por item, inclusive em auditorias de produção, e restaurar o contexto anterior mesmo em falhas. Lotes antigos executam em português por padrão.

Nos metadados da avaliação, registrar o idioma solicitado para a análise de qualidade. Ao reutilizar a qualidade, preservar o valor de origem. Expor o campo no lote, na avaliação e no resumo do histórico, com valor nulo quando desconhecido. O idioma não participa da invalidação das análises.

## Alternativas

Usar a preferência do trabalhador perderia a escolha inicial. Adicionar colunas exigiria migração apesar da existência de metadados JSON.

## Consequências

Os registros antigos permanecem intactos. O idioma solicitado não garante que o modelo obedeça à instrução. Análises complementares geradas em outro momento podem estar em outro idioma.

## Verificação

Testar retomada, falhas, isolamento do contexto, persistência, reutilização incremental e leitura de registros anteriores.

## Referências

[Execução](../../ticket-triage/app/services/batch_analysis.py) · [Planejamento](../../ticket-triage/app/services/analysis_planner.py) · [Testes](../../ticket-triage/tests/test_analysis_language.py)
