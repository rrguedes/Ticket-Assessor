# ADR-0014 — Comparar testes e defeitos com o cenário do ticket

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Casos de teste descrevem verificações planejadas. Defeitos anteriores podem ajudar a investigar recorrência.

## Decisão

Recuperar casos e defeitos em consultas independentes. Excluir o próprio ticket dos defeitos comparados. Validar os IDs devolvidos pelos agentes e reconciliar a classificação dos testes com os cenários e lacunas registrados.

## Alternativas

Aceitar o primeiro resultado da busca como prova criaria falsas coberturas e duplicidades.

## Consequências

A análise de testes mede o desenho dos casos. Confirmar execução ou duplicidade exige evidência adicional.

## Verificação

Verificar exclusão do próprio ticket, divergência de IDs e cobertura total com lacunas.

## Referências

- [app/services/ticket_service.py](../../ticket-triage/app/services/ticket_service.py)
- [app/services/agent/existing_test_case_analyzer.py](../../ticket-triage/app/services/agent/existing_test_case_analyzer.py)
- [app/services/agent/existing_defect_analyzer.py](../../ticket-triage/app/services/agent/existing_defect_analyzer.py)
