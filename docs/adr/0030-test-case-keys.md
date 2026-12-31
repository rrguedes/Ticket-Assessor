# ADR-0030 — Vincular a análise aos casos consultados

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Divergências nos IDs durante avaliações em lote.
- **Substitui** — Nenhum. Complementa o [ADR-0027](0027-defect-retry.md).

## Contexto

Ao gerar uma lista livre, a IA podia repetir, omitir ou inventar IDs. Uma divergência tornava a análise técnica incompleta.

## Decisão

Exigir um campo obrigatório por ID distinto no esquema interno e usar as mesmas chaves na entrada. Derivar os IDs da consulta ao montar a lista pública. Repetir uma vez em caso de saída inválida, mantendo o resultado inconclusivo e a pendência técnica se a validação falhar novamente.

## Alternativas

Uma enumeração ainda permite repetições. Atribuir IDs pela posição pode trocar justificativas. Uma chamada por caso aumenta o custo de todas as avaliações.

## Consequências

Preservam-se API, histórico e critérios de cobertura. O esquema restringe as chaves, mas a qualidade das evidências ainda depende do modelo. A recuperação pode custar uma chamada adicional.

## Verificação

Testar ordem invertida, campos ausentes e extras, IDs repetidos na busca, recuperação e falha persistente.

## Referências

[Agente](../../ticket-triage/app/services/agent/existing_test_case_analyzer.py) · [Testes](../../ticket-triage/tests/test_existing_test_case_analyzer.py)
