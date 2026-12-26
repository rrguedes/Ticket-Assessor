# Cobertura de requisitos

Na tela de avaliação, marque **Cobertura de requisitos**. A API aceita
`check_requirements` nos dois fluxos de avaliação. A consulta a PDFs e a
revisão de requisitos continuam independentes. Se a revisão também for
solicitada, ela recebe as citações validadas e as lacunas como hipóteses.

## Operação

A partir de `ticket-triage`, com o ambiente Python do projeto ativo, use o
mesmo arquivo de ambiente e diretório persistente do Chroma usados pela API.

```powershell
python -m scripts.sync_requirements --project rumo --mode full
python -m scripts.sync_requirements --project rumo --mode incremental
```

A primeira execução requer `full`. Execute uma sincronização por vez.
A incremental reconcilia os IDs e os cabeçalhos dos itens e seus ancestrais,
baixa o conteúdo alterado por revisão e reaproveita vetores pelo hash do
texto contextualizado. Uma mudança na hierarquia pode gerar novos vetores.
O relatório contabiliza requisitos e embeddings separadamente porque um
requisito longo pode gerar vários trechos.

Se itens desaparecerem, verifique os IDs listados, o escopo e as permissões
antes de repetir o comando com `--confirm-removals`. O índice atual segue
disponível até a publicação. O manifesto inclui o snapshot de conteúdo e
aponta para a coleção publicada. Coleções de versões anteriores permanecem
no Chroma. Monitore o uso de disco. Mantenha o diretório de vetores privado.

## Escopo por projeto

Em `app/requirement_sources.json`, adicione um objeto por projeto com chave
única e nome real do projeto na organização configurada. Defina o tipo de
raiz, tipos de requisitos, estados excluídos e campos em ordem de leitura.
Uma lista vazia de `root_work_item_ids` inclui todos os produtos alcançáveis.
Para restringir a consulta, liste os IDs dos produtos. O vínculo utilizado
é `System.Parent`. A busca para no primeiro produto e descarta caminhos que
cruzem projetos. Suítes intermediárias podem ter qualquer profundidade.
O relatório indica itens excluídos por estado ou sem raiz elegível.
Mudanças na fonte ou no modelo de embeddings exigem uma carga completa.

A avaliação usa o projeto do ticket e, para tickets antigos sem esse campo,
o projeto configurado na aplicação. O limite padrão de dez candidatos pode
ser alterado por `REQUIREMENT_CANDIDATE_LIMIT`. Use `REQUIREMENT_SOURCES`
e `REQUIREMENT_INDEX_DIRECTORY` para alterar os caminhos padrão.

## Interpretação

A cobertura se refere aos trechos consultados. O estado e a revisão permitem
distinguir requisitos em elaboração. No RUMO apenas `Removed` está excluído.
Uma lacuna merece revisão humana antes de alterar a especificação. Falha
de consulta, ausência de candidatos e citações inválidas geram um resultado
inconclusivo. Para calibrar a busca, compare os IDs recuperados com requisitos
conhecidos de tickets revisados por produto e tipo de requisito.
