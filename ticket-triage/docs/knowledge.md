# Administração da base de conhecimento

Abra **Base de conhecimento** no menu lateral. A tela mostra o projeto
ativo, a quantidade de itens, a data da última publicação ou verificação
bem-sucedida e as últimas 50 tarefas daquele projeto. Uma data desconhecida
em um índice antigo aparece como **Sem data**. A contagem de testes por
produto pode incluir o mesmo caso em mais de uma suíte.

## Operação

1. Em **Fontes e agendamento**, selecione as fontes que serão sincronizadas
   e confira o plano de testes e os nomes de suíte. Salve a configuração.
2. Para a primeira carga de requisitos, testes ou defeitos, selecione
   **Completa**. Depois use **Incremental**. **Sincronizar tudo** processa
   as fontes habilitadas na ordem configurada.
3. Acompanhe a fila e o histórico. A tela consulta a fila a cada dois segundos
   durante uma execução. É possível cancelar uma tarefa que ainda não começou.
   A execução continua no servidor se o navegador for fechado.
4. Em caso de falha parcial, abra o registro da execução e repita apenas
   a fonte que falhou. Uma falha não desfaz as outras publicações.

## Fontes

- Requisitos usam as regras em `REQUIREMENT_SOURCES`. A incremental reconcilia
  a hierarquia e reutiliza vetores. Remoções exigem a revisão explícita dos IDs
  descrita em [Cobertura de requisitos](requirement-coverage.md).
- Casos de teste usam o plano e as suítes da configuração do projeto. A carga
  incremental consulta a composição atual do plano, reaproveita embeddings
  quando o texto permanece igual e exclui da nova coleção itens fora do plano.
  Depois de trocar o plano ou o modelo de embeddings, faça uma carga completa.
- Defeitos usam os projetos e filtros da configuração do servidor. A incremental
  consulta as alterações desde o último ponto de controle e reconstrói a coleção
  se necessário. A carga completa reconcilia o cache do PostgreSQL com o escopo
  consultado, inclusive retirando entradas ausentes.
- PDFs são lidos no servidor em `KNOWLEDGE_PDF_DIRECTORY`, cujo padrão é
  `app/vector_store`. Os nomes normalizados correspondem às coleções lógicas
  de `GLOSSARY_PDF_COLLECTIONS` do projeto. A primeira carga pelo painel publica
  um manifesto versionado. As seguintes comparam o conteúdo e o modelo.
- A extração de termos pode ser solicitada isoladamente ou após uma execução
  com ao menos uma fonte bem-sucedida. São até cinco propostas por execução.
  A publicação continua dependente de [revisão humana](glossary.md).

## Agendamento e implantação

O intervalo começa desativado. Um valor positivo agenda a primeira execução
para depois desse número de horas. O valor zero cancela as execuções futuras.
A configuração é separada por organização e projeto. Tarefas na fila conservam
os parâmetros salvos quando foram criadas.

A API inicia o processamento em segundo plano. O PostgreSQL mantém a fila,
os resultados e o próximo horário. Um bloqueio consultivo libera apenas um
processador por vez no mesmo banco. Quando a API volta após uma interrupção,
tarefas pendentes são retomadas e as que estavam em execução são marcadas
como interrompidas. Horários perdidos geram uma única execução ao voltar.

Use a mesma configuração e os mesmos arquivos persistentes em todos os
processos da API. Para projetos distintos, configure caminhos próprios para
os índices e snapshots de testes e defeitos. Não execute comandos manuais
de indexação simultaneamente com o painel. O bloqueio cobre os processadores
da fila. Acompanhe o espaço em disco, pois versões anteriores permanecem no
Chroma. O painel usa o acesso existente da API, sem uma função administrativa
de usuário separada.
