# Relatórios de qualidade e produção

Abra **Relatórios** pelo menu, pela Visão geral, pelo Histórico ou por **Ver relatório do lote**. As consultas e exportações usam PostgreSQL e assinaturas locais das dependências. Não há geração de avaliações na leitura. Use **Atualizar relatório** para consultar um lote em andamento.

## Escopo e datas

A origem padrão é o projeto configurado. O relatório geral inclui avaliações individuais e em lote com organização e projeto verificáveis. Registros legados sem escopo continuam no histórico individual. Faça nova avaliação para capturar os metadados atuais. Não preencha datas ou estados antigos com o cadastro atual.

- A visão atual usa a última avaliação salva por ticket dentro do intervalo de avaliação. A histórica conta todas as avaliações. Aplicam-se primeiro as datas inclusivas em UTC, depois a deduplicação e os filtros analíticos.
- A visão do lote utiliza os IDs dos resultados daquela execução, inclusive os reutilizados. O intervalo se refere à data da avaliação original. A aba de erros mostra os erros do lote inteiro, inclusive itens sem avaliação. As revisões humanas associadas podem mudar posteriormente.
- A validade local confere assinaturas das fontes publicadas, configurações, código e glossário disponíveis. Não confirma a revisão atual no Azure nem a versão remota do modelo. Consulte a validade individual para esses dados.
- Produto, área, iteração, severidade, versão encontrada, criação e alteração são capturados na leitura do ticket. Valores ausentes não são inferidos. O produto corresponde a Custom.Product e a versão a Microsoft.VSTS.Build.FoundIn.

## Indicadores e evidências

A nota média é calculada sobre as avaliações selecionadas. As deficiências agrupam achados parciais ou ausentes e usam como denominador as avaliações estruturadas daquele critério. A cobertura percentual divide resultados totais por totais, parciais e ausentes. Sem denominador a tela mostra um traço. Inconclusivos e análises indisponíveis ficam fora do denominador. A aba de tickets permite distinguir erros de consultas não executadas. Os percentuais de produto e evolução seguem essa mesma regra.

Selecione **Cenários e rastreabilidade** em **Análise em lote** para executar a decomposição com as consultas de requisitos e testes. Também é possível solicitar cenários nos detalhes de uma avaliação. Reprocessar em modo completo atualiza vínculos do Azure que tenham mudado isoladamente.

A matriz cruza cenários, com requisitos nas linhas e testes nas colunas. Revisões humanas prevalecem sobre os rótulos automáticos. As ligações vêm da consulta original. A taxa formal divide pares com vínculo formal por pares conhecidos entre os recuperados e inferidos, por cenário. Não mede cobertura de todo o Azure. A fila de gaps prioriza duas ausências, depois uma e por fim cobertura parcial ou vínculo ausente. A classificação de similaridade alta sugere investigação e não confirma reincidência.

O processamento soma segundos registrados em avaliações, desconsiderando resultados integralmente reutilizados no lote. Não é o tempo de parede da fila. Erros técnicos de cenários em lote ficam fora da matriz e podem ser reprocessados. Reutilização de cenários acompanha as dependências versionadas de requisitos e testes.

## Escapes para produção

1. Em **Análise em lote**, busque os defeitos do período. O tipo inicial é Bug. Inclua Defect se aplicável. Para medir o universo do período, garanta uma seleção completa e divida conjuntos acima de 500 IDs em lotes.
2. Em **Finalidade**, escolha **Auditoria de produção** e inicie o lote. A auditoria executa só o agente especializado. A revisão do ticket, o modelo, o código de classificação e a configuração do projeto orientam o reaproveitamento incremental.
3. Abra **Relatórios → Escapes para produção**. A data é a criação do defeito em UTC, independentemente da data da auditoria. O relatório usa uma auditoria por ticket e o gráfico permite trocar indicador e modo.
4. Em **Revisão cadastral**, abra a evidência e compare com o ticket original. Confirmar ou descartar substitui a decisão local da auditoria com data e comentário. A marcação do Azure continua intacta. Uma nova auditoria exige uma nova revisão.

O agente avalia a descrição normalizada, seleciona um trecho numerado e o sistema extrai a citação. Negação explícita difere de tentativa de reprodução sem sucesso. Descrições muito extensas seguem para revisão. A confiança é declarada pelo modelo e não é uma probabilidade calibrada.

- **Declarados** são tickets cujo campo é verdadeiro. A taxa usa como denominador os defeitos auditados únicos da seleção. O indicador caracteriza presença em produção e não prova descoberta após entrega.
- **Divergências** incluem campo falso ou ausente com evidência positiva e campo verdadeiro com evidência negativa. Ausência de campo difere de falso. Preenchimento inclui ambos os valores booleanos.
- **Confirmados** considera somente revisões positivas. **Após revisão** substitui a marcação original pela decisão humana quando disponível. **Potenciais adicionais** considera positivos não declarados e ainda pendentes. A taxa potencial soma estes últimos ao número após revisão e divide pelo total auditado.
- **Dias até resolução** usa a diferença média entre criação e resolução para declarados com ambas as datas válidas.
- A matriz de escapes cruza declarados com o relatório de cenários de uma avaliação da mesma revisão e projeto. Os artefatos consultados podem ter sido criados depois da entrega. Tickets sem essa evidência não entram na matriz.
- O modo usa a primeira fonte com correspondência por palavra inteira, na ordem campo configurado, tags, área, iteração e descrição. Mostra todos os modos encontrados nessa fonte. Um ticket pode entrar em CBL e TWC e conta uma vez no consolidado. A origem é exibida para revisão. Ausência de correspondência fica em Não identificado.

### Configuração por projeto

Os mapas abaixo usam o nome do projeto ativo. O campo específico de modo é opcional. Em projetos sem mapeamento, o valor de produção fica desconhecido e o modo fica sem identificação.

~~~dotenv
PRODUCTION_FIELDS={"RUMO":"Custom.ExistsinProductionBuild"}
PRODUCTION_MODES={"RUMO":["CBL","TWC","IVOC"]}
PRODUCTION_TYPES={"RUMO":["Bug","Defect"]}
PRODUCTION_MODE_FIELDS={}
GAP_PRIORITIES={"both":"Alta","single":"Média","partial":"Baixa"}
~~~

## Exportação e acesso

CSV usa UTF-8 com BOM, separador ponto e vírgula e coluna section. Excel possui uma aba por tabela e metodologia. Ambos recalculam a consulta com os filtros ativos no instante do download, incluindo todas as páginas. Os arquivos podem conter dados internos e citações. Proteja-os conforme os controles de acesso do projeto.

A API usa POST /triage/reports e POST /triage/reports/export/{kind} com o mesmo corpo de filtros. PUT /triage/reports/production/{audit_id} grava a revisão. A implantação requer XlsxWriter e inicialização do backend para criar production_audits.

Consulte os [ADRs 0021 a 0026](../../docs/adr/README.md).
