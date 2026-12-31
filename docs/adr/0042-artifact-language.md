# ADR-0042 — Registrar o idioma e a versão de cada artefato gerado

- **Estado** — Aceito
- **Data do registro** — 2026-12-31
- **Origem** — Fase 4.3 da internacionalização.
- **Substitui** — Nenhum. Complementa os ADRs 0039 e 0040.

## Contexto

O veredito, as análises complementares, os cenários e as propostas de uma
avaliação podem ter sido gerados em requisições e idiomas diferentes.

## Decisão

Registrar o idioma solicitado e uma versão da geração por tipo de artefato.
Derivar a versão do código dos agentes, das instruções de idioma e do idioma
selecionado. Manter a versão de geração separada das dependências que
invalidam uma análise incremental. Copiar os metadados originais ao reutilizar
um resultado e omitir o registro se o artefato antigo não tiver essa informação.

Expor `artifacts` na avaliação, salvo no JSON de metadados, para qualidade,
requisitos, testes e defeitos. Cada relatório de cenários e cada conjunto de
propostas revisadas guarda `artifact` no próprio JSON. Documentos recuperados
e citações permanecem no idioma da fonte.

## Alternativas

Usar o idioma do veredito em todas as seções atribuiria uma origem incorreta
a propostas posteriores. Incluir a preferência na invalidação forçaria reanálises.

## Consequências

As respostas têm campos aditivos, sem migração. A versão identifica a lógica
de geração localizada, não o conteúdo nem a língua efetivamente escrita pelo modelo.

## Verificação

Testar leituras legadas, geração em dois idiomas, reutilização parcial e
preservação dos relatórios e propostas já gravados.

## Referências

[Versões](../../ticket-triage/app/services/analysis_versions.py) ·
[Testes](../../ticket-triage/tests/test_analysis_language.py)
