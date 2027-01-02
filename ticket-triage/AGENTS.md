# Ticket Triage — Backend

As regras de governança do repositório continuam aplicáveis. As regras técnicas abaixo se aplicam ao backend Python, não ao frontend. Os caminhos são relativos a `ticket-triage/`.

## Arquitetura
- Defina modelos ORM exclusivamente em `app/database/models.py`, usando o padrão declarativo do SQLAlchemy.
- Centralize schemas Pydantic em `app/schemas` e interfaces em `app/services/interfaces.py`.
- Mantenha rotas responsáveis pela comunicação HTTP e composição de dependências; preserve a separação entre regras de negócio e infraestrutura.
- Utilize injeção de dependências e contratos conforme os padrões existentes.
- Mantenha agentes de IA em `app/services/agent` e observe as diretrizes específicas desse diretório.
- Toda inferência com modelos de linguagem, inclusive quando chamada fora do diretório dos agentes, deve utilizar o controle de contexto compartilhado em `app/services/agent/context_budget.py` ou estratégia especializada documentada em ADR. Observe as regras de orçamento do AGENTS.md dos agentes.

## Contratos e internacionalização
- Preserve contratos da API, valores históricos e compatibilidade. Valide entradas e saídas com os schemas existentes.
- Respeite `Accept-Language` em respostas, streaming e downloads. Localize mensagens, erros e exportações em `pt-BR` e `en-US`, com português como padrão para idioma não suportado.
- Preserve identificadores, conteúdo original das fontes e citações.

## Validação
- Execute os testes relevantes e as ferramentas de qualidade já configuradas no backend.
- Verifique, conforme o escopo, contratos HTTP, persistência, integrações, erros, compatibilidade e comportamento nos dois idiomas.
- Informe resultados e limitações no relatório de entrega definido pela governança.
