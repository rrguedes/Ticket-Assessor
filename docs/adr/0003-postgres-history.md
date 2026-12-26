# ADR-0003 — Persistir avaliações e evidências no PostgreSQL

- **Estado** — Aceito
- **Data do registro** — 2026-12-26
- **Origem** — Retrospectivo, com base na implementação.
- **Substitui** — Nenhum.

## Contexto

Revisões de um ticket podem mudar a nota, o cenário e a cobertura. A comparação depende do material disponível em cada avaliação.

## Decisão

Guardar avaliações em SQLAlchemy com colunas para consulta e JSON para o ticket normalizado, evidências, auditorias e metadados. Associar relatórios sob demanda à avaliação correspondente. Na inicialização, proteger a criação de tabelas e adições compatíveis de colunas com bloqueio transacional do PostgreSQL.

## Alternativas

Sobrescrever a última avaliação eliminaria a comparação. Normalizar cada resposta de IA aumentaria o custo de evolução dos formatos.

## Consequências

Registros antigos podem ter campos ausentes. Comentários persistidos exigem controle de acesso. Alterações destrutivas exigem planejamento próprio de migração.

## Verificação

Verificar inicialização repetida e leitura de avaliações anteriores à nova coluna.

## Referências

- [app/database/models.py](../../ticket-triage/app/database/models.py)
- [app/main.py](../../ticket-triage/app/main.py)
- [app/services/evaluation_repository.py](../../ticket-triage/app/services/evaluation_repository.py)
