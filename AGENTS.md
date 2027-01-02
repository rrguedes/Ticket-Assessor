# Diretrizes de desenvolvimento

## Regras fundamentais

- Antes de implementar qualquer funcionalidade, analise a
  arquitetura existente e identifique implementações semelhantes.
- Siga os padrões arquiteturais, estruturais e de nomenclatura
  já estabelecidos no projeto.
- Priorize consistência com o código existente.
- Reutilize componentes, abstrações e utilitários existentes.
- Não introduza novos padrões arquiteturais sem justificativa.
- Caso identifique uma oportunidade de mudança arquitetural,
  apresente a proposta antes de implementá-la.

## Registros de decisão arquitetural (ADR)

- Toda modificação significativa exige um novo ADR em `docs/adr/`
  na mesma entrega. Isso inclui mudanças de arquitetura, contratos,
  persistência, integrações, segurança, infraestrutura, dependências
  relevantes, processamento de IA e regras de negócio com impacto
  no comportamento ou na compatibilidade do sistema.
- Antes de implementar, consulte o [catálogo](docs/adr/README.md),
  prepare a proposta pelo [modelo](docs/adr/template.md) e inclua
  o registro no índice. Use `NNNN-short-name.md` com numeração
  sequencial. Registre uma decisão por ADR, mesmo que a implementação
  envolva vários arquivos ou commits.
- Ao substituir uma decisão aceita, preserve o histórico, vincule
  os dois ADRs e atualize seus estados no catálogo.
- Ajustes locais de formatação, redação ou correções que apenas
  restabeleçam o comportamento documentado dispensam novo ADR
  quando não alterarem uma decisão significativa.

## Idioma e nomenclatura

- Use sempre o inglês para os identificadores em todo o projeto,
  incluindo nomes de classes, interfaces, funções, métodos, variáveis,
  parâmetros, constantes, atributos, módulos e chaves de JSON.
- Toda funcionalidade nova ou alterada deve oferecer textos de interface,
  mensagens da API e exportações em `pt-BR` e `en-US`. Use os catálogos de
  tradução e teste a paridade das chaves e dos parâmetros. Inclua textos
  acessíveis, erros e estados vazios. Logs internos podem ser em português.
- Envie `Accept-Language` nas chamadas à API, inclusive no streaming e nos
  downloads. Use português como padrão quando o idioma não for suportado.
  Formate datas e números conforme a preferência do usuário.
- Separe identificadores de rótulos traduzidos. Preserve os contratos e
  valores históricos, o conteúdo original das fontes e as citações.
  Mudar o idioma da interface não deve disparar uma nova avaliação.
- Nos agentes de IA, aplique o idioma solicitado antes de calcular o
  orçamento de contexto. Localize também as mensagens de falha e os
  textos gerados pelo código. Preserve o idioma e a versão de cada
  artefato reutilizado, inclusive em lotes e no histórico.

## Arquitetura

- Respeite os princípios SOLID.
- Mantenha a separação de responsabilidades.
- Utilize injeção de dependências conforme o padrão existente.
- Defina contratos por meio das interfaces existentes.
- Evite acoplamento entre regras de negócio e infraestrutura.

## Backend
Todos os caminhos desta seção são relativos ao diretório ticket-triage/.

- Toda inferência com modelos de linguagem deve usar o controle de contexto
  compartilhado em `app/services/agent/context_budget.py` ou uma estratégia
  especializada documentada em ADR. Considere o prompt final, evidências,
  glossário, instruções de nova tentativa e reserva de resposta. Use o
  tokenizador compatível quando disponível. Limites fixos de caracteres ou
  bytes, isoladamente, não substituem essa medição. Teste entradas acima
  do orçamento e a preservação das referências.
- Defina modelos ORM exclusivamente em app/database/models.py.
- Utilize o padrão declarativo do SQLAlchemy.
- Centralize schemas Pydantic em app/schemas.
- Centralize interfaces em app/services/interfaces.py.
- Mantenha as rotas responsáveis pela comunicação HTTP e
  composição de dependências.
- Mantenha os agentes de IA em app/services/agent.

## Frontend

- Desenvolva a interface em `ticket-triage/frontend/src` com React e
  TypeScript estrito. Use pnpm a partir de `ticket-triage/frontend`.
- Organize por funcionalidade em `features`, mantenha páginas em
  `pages` e reutilize componentes de `components` e `components/ui`.
- Centralize o acesso à API em `services`. Use TanStack Query para
  consultas e preserve o cancelamento do streaming NDJSON.
- Use os tokens de tema e verifique contraste, navegação por teclado,
  telas pequenas e estados de carregamento, erro e ausência de dados.
- Execute `pnpm test` e `pnpm build`. Para alterações de fluxo, rode
  `pnpm test:browser` após o build, com Chrome instalado.

## Implementação

- Preserve o estilo de código existente.
- Evite duplicação de código.
- Não altere funcionalidades fora do escopo solicitado.
- Não adicione dependências desnecessárias.
- Preserve a compatibilidade com funcionalidades existentes.

## Qualidade

- Implemente ou atualize testes para as alterações realizadas.
- Execute os testes relevantes antes de concluir.
- Revise as alterações verificando a aderência à arquitetura.
- Informe os arquivos modificados e justifique as mudanças.

## Revisão obrigatória antes da conclusão

- Verifique a internacionalização de cada fluxo alterado em `pt-BR` e
  `en-US`. Confira o texto exibido, inclusive título da página, rótulos
  acessíveis, mensagens de progresso, erros, relatórios e downloads,
  conforme o escopo. A paridade de chaves dos catálogos é insuficiente
  para detectar textos fixos fora deles. Informe na entrega o que foi
  validado nos dois idiomas e quais lacunas permanecem.
- Confirme que cada mudança significativa possui ADR, que o índice
  está atualizado e que a implementação corresponde à decisão.
  Informe os ADRs relacionados na entrega.
- Compare a implementação realizada com funcionalidades
  semelhantes já existentes no projeto.
- Verifique se cada arquivo, classe e método está na
  camada arquitetural apropriada.
- Verifique se foram introduzidas inconsistências com
  os padrões existentes.
- Corrija eventuais desvios antes de concluir a tarefa.
- Informe explicitamente qualquer exceção às diretrizes
  deste documento e sua justificativa.
