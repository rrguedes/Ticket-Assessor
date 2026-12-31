# ADR-0032 — Compactar eventos repetitivos no resumo

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Descrições com registros extensos excedem a janela do Ollama.
- **Substitui** — Nenhum. Complementa o [ADR-0028](0028-model-aware-tokenization.md).

## Contexto

Os sistemas de origem usam siglas distintas e podem registrar vários campos por evento.

## Decisão

Separar a compactação textual do agente e injetar a função de contagem. No resumo local do ticket, reservar 8192 unidades da janela para resposta, formatação e margem. Quando a entrada textual exceder o restante, amostrar blocos com horários e padrões repetidos, preservando ordem, extremos, eventos raros e vizinhos. Marcar omissões e medir novamente. Manter o original fora do prompt.

## Alternativas

Palavras-chave dependem do produto. Cortar o fim da descrição pode eliminar o relato do usuário. Resumos em várias chamadas aumentam o custo.

## Consequências

Valores numéricos relevantes podem aparecer somente em eventos omitidos. Blocos ambíguos permanecem e o texto pode continuar acima do orçamento. A contagem textual não mede imagens. O módulo poderá ser usado por leitores de anexos sem depender de LangChain.

## Verificação

Testar preservação de narrativa, eventos multilinha, raridades, limites e omissões. Medir o prompt de um ticket extenso com o tokenizador local.

## Referências

[Compactação](../../ticket-triage/app/services/log_compaction.py) · [Testes](../../ticket-triage/tests/test_log_compaction.py)
