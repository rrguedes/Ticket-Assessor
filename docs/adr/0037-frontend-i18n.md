# ADR-0037 — Internacionalizar a interface React com catálogos por idioma

- **Estado** — Proposto
- **Data do registro** — 2026-12-31
- **Origem** — Uso do Ticket Assessor por equipes de língua portuguesa e inglesa.
- **Substitui** — Nenhum.

## Contexto

A interface mantém rótulos em português nos componentes e usa uma região fixa para datas e números. O usuário precisa mudar o idioma sem perder filtros, edições e resultados de análises.

## Decisão

Usar i18next e react-i18next com catálogos locais em português brasileiro e inglês americano. Dar precedência à preferência salva no navegador, seguida dos idiomas do navegador, com português como padrão. Atualizar o idioma do documento e a formatação regional. Incluir Accept-Language em chamadas da API, inclusive streaming e exportações. Traduzir os rótulos de apresentação sem alterar chaves de domínio, evidências e saídas da IA.

## Alternativas

Duplicar componentes por idioma repetiria as regras de apresentação. Traduzir automaticamente as respostas completas poderia modificar citações e identificadores.

## Consequências

Há duas dependências novas no frontend e ambos os catálogos precisam evoluir juntos. A preferência é local ao navegador. O idioma não desencadeia uma nova avaliação.

## Verificação

Conferir paridade das chaves, negociação de idioma, tipos, build e fluxo em navegador nos dois idiomas.

## Referências

[Internacionalização](../../ticket-triage/frontend/src/i18n/index.ts) · [Interface](../../ticket-triage/frontend/src/App.tsx)
