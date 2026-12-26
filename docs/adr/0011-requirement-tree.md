# ADR-0011 — Identificar requisitos pela hierarquia configurada do produto

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Um produto pode chegar a requisitos funcionais por suítes aninhadas ou a requisitos de segurança por outros intermediários.

## Decisão

Configurar raízes, tipos, campos e estados por projeto. Resolver a ancestralidade dos requisitos elegíveis e preservar a hierarquia como metadado. Permitir sincronização completa e incremental com verificação de remoções.

## Alternativas

Codificar uma sequência fixa de níveis descartaria suítes adicionais e hierarquias específicas de outros projetos.

## Consequências

A qualidade do índice depende dos vínculos pai e filho e da configuração local. O caminho dá contexto à busca.

## Verificação

Testar raízes múltiplas, suítes aninhadas, mudança de ancestral e itens fora do escopo.

## Referências

- [app/requirement_sources.json](../../ticket-triage/app/requirement_sources.json)
- [app/services/requirement_index_sync.py](../../ticket-triage/app/services/requirement_index_sync.py)
- [docs/requirement-coverage.md](../../ticket-triage/docs/requirement-coverage.md)
