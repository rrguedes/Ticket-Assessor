# Ticket Triage — Frontend

As regras de governança do repositório continuam aplicáveis. As regras específicas de backend Python não se aplicam ao frontend.

## Arquitetura e implementação
- Desenvolva em `ticket-triage/frontend/src` com React e TypeScript estrito. Use pnpm a partir de `ticket-triage/frontend`.
- Organize por funcionalidade em `features`, mantenha páginas em `pages` e reutilize componentes de `components` e `components/ui`.
- Centralize acesso à API em `services`. Use TanStack Query para consultas e preserve o cancelamento do streaming NDJSON.
- Use os tokens de tema. Verifique contraste, navegação por teclado, telas pequenas e estados de carregamento, erro e ausência de dados.

## Internacionalização
- Envie `Accept-Language` em todas as chamadas à API, inclusive streaming e downloads.
- Use catálogos de tradução para `pt-BR` e `en-US`, incluindo títulos, rótulos acessíveis, progresso, erros, estados vazios, relatórios e downloads. Teste paridade de chaves e parâmetros e verifique textos fixos fora dos catálogos.
- Formate datas e números conforme a preferência do usuário. Separe identificadores de rótulos traduzidos e preserve valores históricos, fontes e citações.
- Mudar o idioma da interface não deve disparar nova avaliação.

## Validação
- Execute `pnpm test` e `pnpm build` a partir de `ticket-triage/frontend`.
- Para alterações de fluxo, execute `pnpm test:browser` após o build, com Chrome instalado.
- Verifique os fluxos afetados nos dois idiomas, acessibilidade, responsividade e estados relevantes. Informe resultados e lacunas no relatório de entrega definido pela governança.
