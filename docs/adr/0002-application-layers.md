# ADR-0002 — Separar rotas, serviços, agentes e persistência

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

A avaliação combina HTTP, acesso ao Azure, modelos e banco de dados. Os mesmos passos atendem à interface individual e ao processamento em lote.

## Decisão

As rotas FastAPI compõem dependências e traduzem HTTP. Serviços coordenam casos de uso, agentes encapsulam interações com IA e repositórios persistem dados. Concentrar contratos em interfaces.py, schemas em app/schemas e modelos ORM em app/database/models.py.

## Alternativas

Concentrar a avaliação nas rotas exigiria adaptar o processamento em segundo plano ao protocolo HTTP.

## Consequências

A composição explícita permite testar serviços com substitutos. Alterações de contrato podem afetar várias implementações.

## Verificação

Exercitar o serviço com agentes simulados e conferir as duas composições na API.

## Referências

- [app/api/routes/tickets.py](../../ticket-triage/app/api/routes/tickets.py)
- [app/services/interfaces.py](../../ticket-triage/app/services/interfaces.py)
- [app/services/ticket_service.py](../../ticket-triage/app/services/ticket_service.py)
