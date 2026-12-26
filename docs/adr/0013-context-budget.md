# ADR-0013 — Limitar o contexto da análise de requisitos

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Tickets extensos e vários candidatos podem ultrapassar a janela do Ollama e provocar HTTP 400.

## Decisão

Reservar margem para instruções e resposta, estimar tamanho por bytes UTF-8 e compactar o cenário. Reduzir o orçamento nas novas tentativas de erro de contexto. Marcar análises limitadas para reprocessamento e evitar concluir um gap com material truncado.

## Alternativas

Aumentar continuamente a janela elevaria o custo de memória e manteria o risco em tickets maiores.

## Consequências

A estimativa conservadora pode abreviar entradas que caberiam no modelo. O relatório precisa sinalizar a limitação.

## Verificação

Simular excesso de contexto e verificar que erros de outra natureza continuam visíveis.

## Referências

- [app/services/agent/chat.py](../../ticket-triage/app/services/agent/chat.py)
- [app/services/agent/requirement_coverage_analyzer.py](../../ticket-triage/app/services/agent/requirement_coverage_analyzer.py)
- [tests/test_requirement_coverage.py](../../ticket-triage/tests/test_requirement_coverage.py)
