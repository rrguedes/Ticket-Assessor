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

A primeira etapa usa a avaliação individual padrão. Cenários e rastreabilidade continuam disponíveis sob demanda na avaliação. Não há seleção incremental, agendamento de lotes ou relatório agregado nesta etapa.
