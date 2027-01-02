# Decisões de arquitetura do Ticket Assessor

Cada ADR (Architecture Decision Record) registra uma decisão e seus efeitos. Os guias em [ticket-triage/docs](../../ticket-triage/docs) detalham a operação da aplicação.

## Como registrar uma mudança

1. Consulte o catálogo e as [diretrizes do projeto](../../AGENTS.md). Copie o [modelo](template.md) para o próximo número livre com quatro dígitos e um nome curto em inglês, como `0021-example.md`.
2. Registre uma decisão por arquivo. Uma decisão pode abranger vários arquivos e commits. Descreva a motivação, as alternativas, os efeitos e como verificar o resultado. Use links relativos e evite dados de tickets e credenciais.
3. Inclua a entrada no índice e apresente a proposta antes de implementar uma mudança arquitetural. Use **Proposto** enquanto a decisão estiver em análise e **Aceito** ou **Rejeitado** conforme o resultado. Mantenha o estado do índice igual ao do arquivo.
4. Para mudar uma decisão aceita, crie outro ADR. Quando aceito, vincule os dois registros nos dois sentidos, marque o anterior como **Substituído** e preserve sua justificativa. Nunca reutilize um número.

A data indica quando o registro foi escrito. Os registros retrospectivos descrevem o comportamento observado na aplicação. Suas alternativas são comparações técnicas feitas no levantamento e não comprovam deliberações históricas. Propostas de funcionalidades futuras, como o [plano de testes](../../ticket-triage/docs/test-plan-workspace.md), continuam separadas das decisões aceitas.

## Catálogo

| Registro | Decisão | Estado |
| --- | --- | --- |
| [ADR-0001](0001-architecture-records.md) | Registrar mudanças significativas em ADRs | Aceito |
| [ADR-0002](0002-application-layers.md) | Separar rotas, serviços, agentes e persistência | Aceito |
| [ADR-0003](0003-postgres-history.md) | Persistir avaliações e evidências no PostgreSQL | Aceito |
| [ADR-0004](0004-web-client.md) | Organizar a interface React por funcionalidade | Aceito |
| [ADR-0005](0005-evaluation-stream.md) | Transmitir a avaliação individual por NDJSON | Aceito |
| [ADR-0006](0006-azure-scope.md) | Delimitar consultas do Azure DevOps por organização e projeto | Aceito |
| [ADR-0007](0007-model-provider.md) | Centralizar a configuração dos modelos de conversa | Aceito |
| [ADR-0008](0008-summary-cache.md) | Reutilizar resumos e incorporar evidências visuais opcionais | Aceito |
| [ADR-0009](0009-quality-scoring.md) | Calcular a nota de qualidade a partir de evidências | Aceito |
| [ADR-0010](0010-knowledge-indexes.md) | Publicar índices de conhecimento separados por fonte | Aceito |
| [ADR-0011](0011-requirement-tree.md) | Identificar requisitos pela hierarquia configurada do produto | Aceito |
| [ADR-0012](0012-coverage-evidence.md) | Validar a cobertura de requisitos com evidências recuperadas | Aceito |
| [ADR-0013](0013-context-budget.md) | Limitar o contexto da análise de requisitos | Aceito |
| [ADR-0014](0014-test-and-defect-evidence.md) | Comparar testes e defeitos com o cenário do ticket | Aceito |
| [ADR-0015](0015-reviewed-proposals.md) | Gerar e revisar propostas sob demanda | Aceito |
| [ADR-0016](0016-scenario-traceability.md) | Analisar cenários e separar vínculos formais de inferências | Aceito |
| [ADR-0017](0017-controlled-glossary.md) | Reutilizar termos publicados por organização e projeto | Aceito |
| [ADR-0018](0018-persistent-jobs.md) | Coordenar tarefas de conhecimento e lotes pelo PostgreSQL | Aceito |
| [ADR-0019](0019-batch-checkpoints.md) | Salvar o progresso do lote por ticket | Aceito |
| [ADR-0020](0020-incremental-analysis.md) | Planejar a reutilização por dependência de cada análise | Aceito |
| [ADR-0021](0021-report-scope.md) | Consolidar avaliações por projeto e execução | Aceito |
| [ADR-0022](0022-report-metrics.md) | Separar unidades e denominadores de cobertura | Aceito |
| [ADR-0023](0023-production-audit.md) | Auditar presença em produção separadamente | Aceito |
| [ADR-0024](0024-batch-scenarios.md) | Versionar cenários em lote | Aceito |
| [ADR-0025](0025-gap-priority.md) | Ordenar lacunas por regras determinísticas | Aceito |
| [ADR-0026](0026-report-export.md) | Exportar a mesma seleção em CSV e Excel | Aceito |
| [ADR-0027](0027-defect-retry.md) | Isolar falhas na validação dos defeitos comparados | Aceito |
| [ADR-0028](0028-model-aware-tokenization.md) | Contagem de tokens compatível com o modelo de IA | Aceito |
| [ADR-0029](0029-duplicate-requirements.md) | Tratar propostas de requisitos repetidas | Aceito |
| [ADR-0030](0030-test-case-keys.md) | Vincular a análise aos casos consultados | Aceito |
| [ADR-0031](0031-step-numbering.md) | Numerar passos de teste em Python | Aceito |
| [ADR-0032](0032-log-compaction.md) | Compactar eventos repetitivos no resumo | Aceito |
| [ADR-0033](0033-proposal-context.md) | Compartilhar o orçamento de contexto entre resumo e propostas | Aceito |
| [ADR-0034](0034-absent-evidence.md) | Normalizar declarações de ausência na avaliação | Aceito |
| [ADR-0035](0035-scenario-context.md) | Limitar o contexto da separação de cenários | Aceito |
| [ADR-0036](0036-agent-context.md) | Verificar o contexto nas demais inferências | Aceito |
| [ADR-0037](0037-frontend-i18n.md) | Internacionalizar a interface React com catálogos por idioma | Aceito |
| [ADR-0038](0038-backend-i18n.md) | Localizar respostas e exportações sem alterar o histórico | Aceito |
| [ADR-0039](0039-ai-language.md) | Gerar textos dos agentes no idioma da requisição | Aceito |
| [ADR-0040](0040-analysis-language.md) | Preservar o idioma de execução dos lotes e da avaliação de qualidade | Aceito |
| [ADR-0041](0041-defect-wiql-time.md) | Preservar o horário na consulta incremental de defeitos | Aceito |
| [ADR-0042](0042-artifact-language.md) | Registrar o idioma e a versão de cada artefato gerado | Aceito |
| [ADR-0043](0043-history-translation.md) | Traduzir avaliações históricas sob demanda com cache por artefato | Proposto |
