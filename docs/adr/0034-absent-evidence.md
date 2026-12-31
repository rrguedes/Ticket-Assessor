# ADR-0034 — Normalizar declarações de ausência na avaliação

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — O avaliador explicou a ausência de critérios no campo de evidência.
- **Substitui** — Nenhum. Complementa o [ADR-0009](0009-quality-scoring.md).

## Contexto

Para um achado ausente, uma justificativa textual no lugar de null provocava nova inferência mesmo quando apenas declarava a ausência.

## Decisão

Antes de validar a resposta da IA, converter em null apenas declarações completas de ausência reconhecidas para a dimensão marcada como absent. Preservar o contrato dos dados salvos, as verificações de consistência e a pontuação.

## Alternativas

Limpar toda evidência de um achado ausente poderia ocultar fatos contraditórios. Repetir toda resposta com erro de formato aumenta a latência.

## Consequências

Frases desconhecidas, ambíguas ou com fatos adicionais continuam sujeitas à reavaliação. O histórico permanece intacto.

## Verificação

Testar a frase observada, a nota equivalente à ausência com null e novas tentativas quando houver contradições.

## Referências

[Avaliador](../../ticket-triage/app/services/agent/ticket_evaluator_agent.py) · [Testes](../../ticket-triage/tests/test_ticket_evaluator_agent.py)
