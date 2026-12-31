# ADR-0038 — Localizar respostas e exportações sem alterar o histórico

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Interface bilíngue e relatórios em português e inglês.
- **Substitui** — Nenhum. Complementa o [ADR-0026](0026-report-export.md) e o [ADR-0037](0037-frontend-i18n.md).

## Contexto

A aplicação atende usuários com idiomas diferentes no mesmo projeto. Há classificações históricas em português usadas em filtros e cálculos. Uma troca direta desses valores quebraria a comparação e a leitura dos registros atuais.

## Decisão

Negociar pt-BR ou en-US por requisição com Accept-Language e pesos de preferência. Usar pt-BR na ausência de correspondência. Identificar a variante por Content-Language e Vary. Compartilhar um catálogo de mensagens operacionais entre respostas HTTP, eventos NDJSON e tarefas. Acrescentar códigos de erro estáveis mantendo a estrutura de detail.

Separar identificadores e textos de apresentação nos relatórios. Compatibilizar classificações históricas e filtros com os códigos. Preservar nomes de campos, valores de filtros legados e métricas na resposta JSON. Localizar a apresentação das tabelas no CSV e no Excel a partir da mesma seleção. Manter a proteção contra fórmulas.

## Alternativas

Gravar traduções no banco exigiria migração e afetaria o histórico. Traduzir recursivamente qualquer string poderia modificar citações, títulos e observações de revisores. Uma variável global de idioma poderia misturar requisições simultâneas.

## Consequências

O idioma acompanha a requisição, inclusive durante o streaming. Textos do Azure DevOps, evidências, comentários humanos e respostas da IA continuam no idioma de origem. Identificadores permanecem disponíveis para automação. Os títulos de planilhas e cabeçalhos exportados passam a variar conforme o idioma.

## Verificação

Testar preferências e fallback, requisições concorrentes, erros e validações, streaming, filtros e classificações antigas, consistência das métricas, CSV e planilhas nos dois idiomas.

## Referências

[Negociação HTTP](../../ticket-triage/app/api/localization.py) · [Exportação](../../ticket-triage/app/services/report_export.py) · [Testes](../../ticket-triage/tests/test_localization.py)
