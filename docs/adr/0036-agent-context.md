# ADR-0036 — Verificar o contexto nas demais inferências

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Auditoria das chamadas de IA após falhas em lote.
- **Substitui** — Nenhum. Complementa [ADR-0033](0033-proposal-context.md) e [ADR-0013](0013-context-budget.md).

## Contexto

O resumo principal não limita os campos originais da avaliação, os candidatos recuperados nem as chamadas auxiliares. A auditoria de produção usava limites em bytes mesmo com tokenizador disponível.

## Decisão

Centralizar a reserva e a conferência das mensagens finais, incluindo novas tentativas. Permitir compactação de logs em texto bruto. Preservar os IDs e os campos estruturados. A cobertura de requisitos mantém a seleção especializada de candidatos e verifica a entrada final.

Se o conteúdo não couber, manter a pendência técnica de comparações e resumos auxiliares, sem atribuir uma nota fictícia. Na auditoria de produção, preservar o texto completo para não perder negações e marcar como incerto quando não couber. No glossário, preservar as fontes e recusar inferência excessiva.

## Alternativas

Truncar entradas serializadas pode corromper IDs e citações. Limites por bytes desperdiçam espaço quando há contagem compatível.

## Consequências

A medição tem custo local. A janela configurada prevalece. Para chamadas sem janela conhecida, adotar a janela local de referência de 32.768 tokens. Isso também estende a proteção dos ADRs 0033 e 0035 a esses modelos, sem garantir que o provedor suporte esse tamanho. O histórico não é reescrito.

## Verificação

Cobrir limites, margens, novas tentativas, vínculos, respostas inconclusivas e ausência de inferência em caso de excesso.

## Referências

[Controle compartilhado](../../ticket-triage/app/services/agent/context_budget.py) · [Testes](../../ticket-triage/tests/test_context_budget.py)
