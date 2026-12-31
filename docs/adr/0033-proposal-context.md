# ADR-0033 — Compartilhar o orçamento de contexto entre resumo e propostas

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — O redator de requisitos excedeu a janela ao ler novamente a descrição original.
- **Substitui** — Nenhum. Complementa [ADR-0028](0028-model-aware-tokenization.md) e [ADR-0032](0032-log-compaction.md).

## Contexto

Os revisores recebem evidências e propostas completas. O tamanho de cada mensagem depende também da serialização e das instruções de correção.

## Decisão

Para modelos com janela configurada, medir as mensagens de cada chamada, reservando pelo menos 8192 unidades para resposta, esquema e formatação. Usar o contador do modelo com estimativa conservadora em bytes quando necessário. Compactar primeiro os maiores campos de evidência com logs, medindo o JSON resultante. Preservar propostas, glossário, referências e dados originais. Se a entrada ainda exceder o orçamento, interromper antes da inferência e informar o motivo.

## Alternativas

Usar apenas o resumo perderia fontes citáveis. Cortar JSON pronto comprometeria sua estrutura. Aumentar a janela elevaria o custo de memória.

## Consequências

Há custo local de contagem. Imagens e formatação interna do provedor não são medidas diretamente. Modelos sem janela configurada mantêm o comportamento anterior. Uma proposta excessiva permanece sem gravação.

## Verificação

Testar os dois formatos de mensagem, revisões, correção, limites e preservação das fontes.

## Referências

[Orçamento](../../ticket-triage/app/services/agent/context_budget.py) · [Testes](../../ticket-triage/tests/test_context_budget.py)
