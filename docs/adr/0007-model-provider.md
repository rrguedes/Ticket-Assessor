# ADR-0007 — Centralizar a configuração dos modelos de conversa

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Os agentes usam modelos locais ou remotos e precisam de parâmetros específicos por tarefa.

## Decisão

Criar modelos de conversa pela fábrica em chat.py. Selecionar Ollama ou OpenAI por configuração. Usar schemas estruturados quando a resposta alimenta regras de negócio e validar os dados antes da persistência.

## Alternativas

Configurar o provedor em cada agente duplicaria parâmetros e aumentaria o risco de divergência.

## Consequências

A troca de provedor exige verificar suporte à saída estruturada. O processamento remoto exige avaliar quais dados podem sair do ambiente.

## Verificação

Verificar a configuração dos dois provedores e a rejeição de respostas incompatíveis com o schema.

## Referências

- [app/config.py](../../ticket-triage/app/config.py)
- [app/services/agent/chat.py](../../ticket-triage/app/services/agent/chat.py)
- [app/schemas/ticket.py](../../ticket-triage/app/schemas/ticket.py)
