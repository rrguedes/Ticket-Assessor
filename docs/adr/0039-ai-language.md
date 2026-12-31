# ADR-0039 — Gerar textos dos agentes no idioma da requisição

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Internacionalização das análises.
- **Substitui** — Nenhum. Complementa o [ADR-0038](0038-backend-i18n.md).

## Contexto

As instruções exigiam respostas em português mesmo em solicitações em inglês.
Os contratos estruturados incluem classificações com valores fixos em português.

## Decisão

Resolver o idioma da narrativa nas instruções de sistema antes de calcular o
orçamento de contexto. Manter chaves, enumerações, identificadores, citações
e dados originais. Usar o prompt localizado na assinatura do cache de resumos.
Aplicar as mesmas regras de consistência na avaliação em inglês.
Incluir o código das instruções de idioma na versão dos agentes que usam IA.
A preferência do usuário não altera a versão nem invalida resultados anteriores.

## Alternativas

Uma segunda inferência para tradução aumentaria a latência e poderia alterar
evidências. Traduzir os valores enumerados quebraria contratos existentes.

## Consequências

As novas gerações seguem o idioma solicitado com português como padrão.
As avaliações salvas permanecem como foram produzidas. A fluência da resposta
depende da capacidade do modelo de seguir as instruções.

## Verificação

Testar a resolução por contexto, o orçamento com entradas extensas, a
preservação das fontes e as validações de qualidade nos dois idiomas.

## Referências

[Instruções](../../ticket-triage/app/services/agent/output_language.py) · [Testes](../../ticket-triage/tests/test_ai_language.py)
