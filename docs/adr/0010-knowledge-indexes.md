# ADR-0010 — Publicar índices de conhecimento separados por fonte

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Requisitos, testes, defeitos e PDFs possuem ciclos de atualização e metadados diferentes.

## Decisão

Manter coleções Chroma e referências de publicação por fonte. Os sincronizadores preparam os dados e publicam manifestos que identificam as coleções disponíveis. Reaproveitar vetores compatíveis quando o sincronizador permitir.

## Alternativas

Uma coleção única exigiria filtros e políticas de atualização comuns a fontes heterogêneas.

## Consequências

A leitura usa os índices publicados. A operação precisa preservar o diretório persistente, os manifestos e a compatibilidade dos embeddings.

## Verificação

Conferir contagens, publicação após sucesso e comportamento em falha de sincronização.

## Referências

- [app/services/agent/rag/requirement_index.py](../../ticket-triage/app/services/agent/rag/requirement_index.py)
- [app/services/agent/rag/test_case_index.py](../../ticket-triage/app/services/agent/rag/test_case_index.py)
- [app/services/agent/rag/defect_index.py](../../ticket-triage/app/services/agent/rag/defect_index.py)
- [app/services/agent/rag/document_sync.py](../../ticket-triage/app/services/agent/rag/document_sync.py)
