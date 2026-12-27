# Análise em lote

Abra **Análise em lote** no menu do projeto ativo. A busca consulta o Azure DevOps em modo de leitura. O tipo inicial é Bug. Use Limpar filtros para buscar apenas pelos IDs. Tipos, estados e severidades aceitam seleção múltipla e inclusão manual. Os estados sugeridos acompanham os tipos selecionados. As severidades sugeridas vêm do tipo Bug. Área e iteração oferecem sugestões do projeto ativo. Cole IDs separados por espaços, vírgulas, ponto e vírgula ou linhas. A interface remove duplicados. Os filtros são cumulativos. Área e iteração recebem caminhos completos e incluem descendentes. Informe os nomes de estados e severidades conforme o projeto. Os períodos usam dias relativos a @Today.

Confira a prévia e desmarque os tickets que deseja excluir. Cada busca e execução aceita até 500 tickets. A qualidade é sempre avaliada. Requisitos, testes, documentos e defeitos similares são opcionais. Cada nova execução avalia todos os IDs selecionados usando a versão disponível no momento do processamento. Os detalhes de cada avaliação ficam acessíveis em **Tickets e resultados**.

## Operação

A API deve estar em execução. O navegador pode ser fechado. O worker compartilha o bloqueio da Central de Conhecimento e dá preferência a sincronizações pendentes entre tickets. A fila usa background_jobs com kind=batch e escopo de organização e projeto. Os IDs e opções ficam no payload. O campo stage identifica o ticket em andamento. O mapa results contém o ID da avaliação ou erro por ticket.

Pausar e cancelar aguardam o ticket atual. Se ele for o último, o lote termina normalmente. Retomar continua um lote pausado. Cancelar encerra o restante de forma definitiva. Reprocessar falhas mantém os sucessos de lotes concluídos. Reiniciar a API recupera automaticamente o trabalho interrompido quando o mesmo projeto está ativo. Uma inferência interrompida pode ser repetida. A avaliação e o progresso são gravados na mesma transação.

## API

- GET /triage/batches/options consulta as sugestões do Azure DevOps.
- POST /triage/batches/preview consulta filtros estruturados.
- POST /triage/batches valida a seleção no projeto e enfileira a execução.
- GET /triage/batches lista execuções e resultados do projeto.
- POST /triage/batches/{id}/{action} aceita pause, resume, cancel e retry.

## Execução incremental

A interface inicia no modo incremental. A API mantém full quando o campo mode é omitido. POST /triage/batches/plan recebe a mesma seleção de IDs e consultas que a criação do lote e devolve a situação, os motivos e a decisão por ticket.

- full executa todas as análises solicitadas.
- incremental calcula apenas as análises pendentes ou desatualizadas.
- pending processa apenas tickets sem avaliação anterior.
- stale atualiza apenas avaliações existentes e desatualizadas.

A prévia usa a revisão do Azure DevOps. Ao executar, cada ticket é consultado novamente e comparado por conteúdo, incluindo comentários e imagens disponíveis. O total na fila inclui essas verificações. Uma avaliação válida é referenciada sem duplicar o histórico. Se uma consulta precisar de atualização, a nova avaliação registra quais resultados vieram da anterior. A comparação usa a avaliação mais recente do ticket no projeto. Consultas ausentes nessa avaliação voltam a ser executadas se solicitadas.

O campo analysis_metadata guarda escopo, revisão, assinatura do conteúdo, dependências por agente, resultados reutilizados e consultas com problemas técnicos. Avaliações legadas identificáveis pelo projeto são consideradas desatualizadas e seus resultados nunca são reutilizados. A organização de registros sem escopo não pode ser confirmada. O histórico é mantido.

Cada fonte é invalidada por inteiro quando sua assinatura muda. Nomes de coleções temporárias e horários de sincronização são ignorados nos índices versionados. PDFs antigos sem digest usam o nome da coleção até a publicação pelo sincronizador. A identificação local usa o digest do modelo do Ollama. Modelos remotos e de embeddings usam o nome configurado. Reinicie a API após alterações de código ou prompts.

Resultados comprometidos por falhas técnicas precisam de reprocessamento. Uma tentativa de recuperar falhas parciais de um lote pending passa a usar incremental pois a primeira avaliação já foi salva. Cenários e rastreabilidade também podem ser solicitados pelo lote com check_scenarios. Use purpose=production para executar exclusivamente a auditoria de produção. Consulte [Relatórios](reports.md). Na análise individual, Verificar validade consulta a prévia, Atualizar incrementalmente envia incremental=true e Avaliar ticket preserva a execução completa.
