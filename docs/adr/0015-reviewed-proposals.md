# ADR-0015 — Gerar e revisar propostas sob demanda

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Após identificar uma lacuna, o analista pode precisar de um requisito ou caso de teste complementar.

## Decisão

A partir da avaliação salva, montar o contexto, gerar propostas e submetê-las a um agente revisor. Guardar o resultado na avaliação e manter a publicação no Azure fora desse fluxo.

## Alternativas

Gerar propostas automaticamente para todos os tickets aumentaria custo e quantidade de sugestões sem demanda.

## Consequências

A revisão adiciona inferência. A equipe continua responsável por validar a mudança antes de incorporá-la ao processo.

## Verificação

Conferir associação com a avaliação, recuperação de propostas existentes e ausência de publicação automática.

## Referências

- [app/services/requirement_service.py](../../ticket-triage/app/services/requirement_service.py)
- [app/services/additional_coverage.py](../../ticket-triage/app/services/additional_coverage.py)
