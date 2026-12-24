# Proposta para a tela Plano de testes

Esta é uma proposta para a próxima etapa. A avaliação atual permanece responsável por comparar evidências. A preparação do plano começa apenas quando o analista a solicita.

## Fluxo de trabalho

1. Abrir **Plano de testes** a partir de uma avaliação salva ou do histórico. Fixar o ID da avaliação, a revisão do ticket e o escopo escolhido pelo analista, incluindo produto, modo de operação e objetivo da regressão.
2. Exibir os critérios de aceite e as lacunas da avaliação. Permitir que QA confirme ou edite os cenários relevantes antes da seleção.
3. Em **Casos existentes**, começar pelos casos analisados e ampliar a pesquisa no índice por cenário e por produto. Os três resultados da avaliação inicial são um ponto de partida. Pesquisar também por ID e título e permitir inclusão manual.
4. Apresentar a justificativa de inclusão para cada candidato, os cenários associados e as restrições de execução. Distinguir casos reutilizáveis, casos que precisam de adaptação e regressões relacionadas. Não pré-selecionar um caso apenas pela similaridade. Uma regressão útil pode não cobrir diretamente o defeito.
5. Em **Lacunas**, recalcular o que falta considerando apenas os casos selecionados. Gerar propostas novas sob demanda para as lacunas confirmadas. Exibir título, objetivo, pré-condições, passos e resultados esperados. Permitir editar, aceitar ou descartar cada proposta. Sinalizar possíveis duplicações antes de incluí-la.
6. Em **Revisão**, mostrar uma matriz de cenários por caso, a origem de cada item e os riscos ainda abertos. Salvar um rascunho local e exportar a seleção. Deixar a publicação no Azure DevOps para uma etapa posterior, com confirmação explícita.

## Implementação sugerida

- Criar uma página própria com rota por avaliação e uma funcionalidade em `frontend/src/features/test-plans`. Manter a análise atual somente para leitura.
- Consultar o índice completo pelo backend. Preservar projeto, ID, revisão, plano de origem e suítes de cada caso. Deduplicar por projeto e ID, preservando múltiplas origens. Destacar revisões posteriores e passos compartilhados não expandidos.
- Separar o serviço de busca e seleção do agente de geração. Reaproveitar a análise persistida quando ID e revisão coincidirem. Não disparar geração ao abrir a tela.
- Persistir o rascunho e as decisões de QA no PostgreSQL, associados à avaliação de origem. Manter os campos estruturados em inglês e os textos visíveis em português.

## Critérios de aceite

- O analista consegue montar um plano apenas com casos existentes, sem gerar casos novos.
- O mesmo caso em várias suítes aparece uma vez na seleção. Casos parciais não fecham lacunas sem evidência.
- Remover um caso atualiza a matriz e reabre as lacunas correspondentes. Alterações de revisão são sinalizadas antes da reutilização.
- Falhas de geração preservam a seleção manual. Reabrir o rascunho recupera as decisões anteriores sem modificar a avaliação original.
- Não há gravação no Azure DevOps nesta etapa.
