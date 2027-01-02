# Governança de desenvolvimento

## Princípios
- Priorize correção, simplicidade, legibilidade, manutenção e consistência com a arquitetura existente. A velocidade de implementação não deve exceder a capacidade de revisão humana.
- Analise implementações semelhantes e reutilize componentes, abstrações e utilitários existentes. Aplique SOLID, KISS, DRY e YAGNI pragmaticamente.
- Não invente requisitos, introduza padrões arquiteturais ou expanda o escopo sem aprovação. Registre problemas não relacionados separadamente.
- Evite abstrações prematuras, wrappers sem responsabilidade relevante, fragmentação excessiva de métodos e código verboso. Não sacrifique legibilidade para reduzir linhas. Justifique novas abstrações; comente decisões não evidentes.

## Fluxo obrigatório
1. **Análise:** sem modificar arquivos, compreenda o comportamento atual e esperado, consulte ADRs e implementações semelhantes, identifique contratos, riscos, ambiguidades e alterações locais.
2. **Plano:** apresente objetivo, escopo, abordagem e justificativa, arquivos previstos, reutilização, impactos, critérios de aceitação, testes, ADRs, riscos e incrementos revisáveis. Aguarde aprovação explícita. Para tarefas triviais, use um plano simplificado.
3. **Implementação:** execute apenas o incremento autorizado. Mantenha o diff pequeno, coeso e testável, preferencialmente apto a um commit independente. Não misture refatorações não relacionadas ou formatação. Se a abordagem ou escopo mudar, interrompa e solicite aprovação.
4. **Revisão:** inspecione o diff, execute as verificações aplicáveis e apresente o relatório de entrega. Aguarde aprovação antes do próximo incremento. A aprovação do plano não autoriza automaticamente todos os incrementos; o usuário pode autorizá-los explicitamente em conjunto.
5. **Aceitação:** somente o usuário pode aceitar a mudança. Testes aprovados e ausência de objeções não constituem aprovação.

Estados: Proposto; Em implementação; Aguardando revisão; Aceito.

## ADRs
- Toda modificação significativa exige ADR em `docs/adr/` na mesma entrega: arquitetura, contratos, persistência, integrações, segurança, infraestrutura, dependências relevantes, processamento de IA e regras de negócio com impacto comportamental ou de compatibilidade.
- Consulte `docs/adr/README.md` e prepare a proposta conforme `docs/adr/template.md` durante o planejamento. Após aprovação, registre a decisão e atualize o índice. Use `NNNN-short-name.md` com numeração sequencial; uma decisão por ADR, independentemente de arquivos ou commits.
- Ao substituir decisão aceita, preserve o histórico, vincule os ADRs e atualize seus estados.
- Formatação, redação e correções que apenas restabeleçam comportamento documentado dispensam ADR quando não alterarem decisão significativa. ADR não substitui aprovação humana.

## Arquitetura e implementação
- Preserve separação de responsabilidades, injeção de dependências, interfaces e padrões existentes. Evite dependências circulares e acoplamento entre negócio e infraestrutura.
- Não altere contratos públicos, schemas de banco, infraestrutura, dependências ou funcionalidades existentes sem aprovação específica quando houver impacto. Não adicione dependências desnecessárias.
- Preserve compatibilidade. Trate erros explicitamente; não oculte falhas com fallbacks nem substitua dados reais silenciosamente por dados fictícios.

## Idioma e internacionalização
- Use inglês em todos os identificadores, incluindo classes, interfaces, funções, métodos, variáveis, parâmetros, constantes, atributos, módulos e chaves JSON.
- Toda funcionalidade nova ou alterada deve oferecer textos de interface, mensagens de API e exportações em `pt-BR` e `en-US`. Use catálogos e teste paridade de chaves e parâmetros. Inclua textos acessíveis, erros e estados vazios. Logs internos podem ser em português.
- Use português como padrão para idioma não suportado. Formate datas e números conforme a preferência do usuário.
- Separe identificadores de rótulos traduzidos. Preserve contratos, valores históricos, conteúdo original das fontes e citações. Mudar idioma da interface não deve disparar nova avaliação.
- Na revisão, verifique os fluxos nos dois idiomas, incluindo títulos, rótulos acessíveis, progresso, erros, relatórios e downloads conforme o escopo. Paridade de chaves não detecta todos os textos fixos. Informe o que foi validado e as lacunas.

## Testes e qualidade
- Defina critérios de aceitação antes de implementar. Adicione ou atualize testes para mudanças de comportamento.
- Use TDD quando aplicável: Red (teste falha pelo motivo esperado), Green (implementação mínima), Refactor (melhoria preservando comportamento). Para mudanças significativas, apresente os testes para revisão antes da implementação. Reproduza bugs com teste antes da correção quando possível.
- Teste comportamento observável, cenários positivos, negativos e fronteiras relevantes. Evite mocks excessivos. Não remova, desabilite ou enfraqueça testes para fazê-los passar; não altere resultados esperados sem justificativa funcional e aprovação.
- Execute testes relevantes, lint, formatação, tipos e análise estática configurados no projeto. Não introduza ferramentas sem aprovação nem enfraqueça configurações de qualidade. Execute `git diff --check`.
- Diferencie falhas preexistentes das introduzidas. Nunca declare uma verificação aprovada sem executá-la. Informe comandos, resultados e limitações.

## Git, branches e Pull Requests
- O usuário é responsável pela estratégia de branches, commits e Pull Requests (PRs), incluindo seu escopo e agrupamento de incrementos.
- Durante o planejamento, proponha uma estratégia de organização das mudanças quando pertinente, sem executá-la automaticamente.
- Um incremento é uma unidade de implementação e revisão humana; não implica um commit, branch ou PR independente.
- Não crie, altere, exclua ou troque de branch sem autorização explícita.
- Não execute commits, pushes, merges, rebases ou cherry-picks sem autorização explícita.
- Não crie, modifique ou encerre Pull Requests sem autorização explícita.
- Não determine unilateralmente quais incrementos devem compor um commit ou PR.
- Verifique a branch atual e o estado do repositório antes de implementar e antes de executar operações Git autorizadas.
- Preserve alterações locais do usuário; não sobrescreva ou reverta trabalho não relacionado. Não execute operações destrutivas nem reescreva o histórico.
- A aprovação de um plano ou incremento não implica autorização para operações Git. A aprovação de um commit não implica autorização para push, criação de PR ou merge.
- Quando solicitado, prepare propostas de mensagens de commit, títulos e descrições de PRs.
- Inspecione o diff completo do incremento e identifique arquivos criados, modificados e removidos.
- A decisão final sobre a integração das mudanças ao projeto pertence ao usuário.

## Revisão obrigatória
- Confirme requisitos, critérios de aceitação, escopo, compatibilidade e riscos de regressão.
- Compare com implementações semelhantes; verifique camadas, padrões, duplicação, abstrações e complexidade.
- Confirme autorização de dependências e contratos, ADRs correspondentes e índice atualizado.
- Verifique internacionalização, credenciais, dados sensíveis, validação de entradas e saídas, falhas e integridade dos dados.
- Corrija desvios dentro do escopo autorizado. Se exigirem expansão ou mudança arquitetural, solicite aprovação. Informe exceções e justificativas.

## Relatório por incremento
Apresente de forma concisa:
1. Objetivo e comportamento antes/depois.
2. Arquivos criados, modificados e removidos, responsabilidades, justificativas, referências relevantes e dimensão do diff.
3. Decisões técnicas, reutilização, novas abstrações, alternativas relevantes e ADRs.
4. Testes, comandos e resultados, validações nos dois idiomas, avaliações de IA quando aplicáveis e verificações não executadas.
5. Riscos, premissas, limitações, exceções e problemas preexistentes.
6. Ordem sugerida de leitura do código, pontos de maior risco ou complexidade, como reproduzir/validar o comportamento e próximo incremento proposto.
7. Estado: **Aguardando revisão e aprovação do usuário.**

Não avance, faça commit ou declare aceitação sem autorização explícita.
