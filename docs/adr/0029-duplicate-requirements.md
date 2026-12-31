# ADR-0029 — Tratar propostas de requisitos repetidas

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Falha na geração de propostas de requisitos.
- **Substitui** — Nenhum.

## Contexto

O redator e o revisor podem repetir um enunciado, impedindo a revisão inteira.

## Decisão

Na saída dos dois agentes, validar os campos e o limite de três propostas antes de eliminar cópias equivalentes. Preservar a primeira ocorrência e as perguntas. Comparar enunciados sem distinguir maiúsculas e minúsculas. Se outros campos divergirem, solicitar uma única correção. Rejeitar conflitos persistentes antes de salvar.

## Alternativas

Manter sempre a primeira versão poderia descartar evidências de segurança. Repetir a geração para cópias idênticas aumentaria a latência sem necessidade.

## Consequências

O contrato de unicidade permanece. Cada agente pode fazer uma chamada adicional. Paráfrases continuam sujeitas à revisão humana.

## Verificação

Testar cópias, divergências corrigidas e persistentes e a validação do conjunto final.

## Referências

[Geração](../../ticket-triage/app/services/agent/requirement_recommender.py) · [Testes](../../ticket-triage/tests/test_requirement_service.py) · [ADR-0027](0027-defect-retry.md)
