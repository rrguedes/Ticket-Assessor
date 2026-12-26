# ADR-0004 — Organizar a interface React por funcionalidade

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

A aplicação precisa oferecer avaliação, histórico e administração no navegador e manter acesso à interface anterior.

## Decisão

Desenvolver em ticket-triage/frontend com React, TypeScript estrito e pnpm. Separar páginas, funcionalidades, componentes e serviços HTTP. Usar TanStack Query para consultas. FastAPI serve o build na raiz e a interface anterior em /legacy.

## Alternativas

Manter toda a interface em scripts estáticos dificultaria compartilhar estado, contratos e componentes entre páginas.

## Consequências

O build precisa ocorrer antes da implantação. Sem o build, a raiz pode servir a interface anterior.

## Verificação

Executar os testes, o build e a suíte de navegador no workspace do frontend.

## Referências

- [frontend/src/App.tsx](../../ticket-triage/frontend/src/App.tsx)
- [frontend/package.json](../../ticket-triage/frontend/package.json)
- [app/main.py](../../ticket-triage/app/main.py)
