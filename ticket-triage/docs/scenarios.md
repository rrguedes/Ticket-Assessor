# Cenários e rastreabilidade

Abra uma avaliação atual ou histórica e acesse **Cenários e rastreabilidade**.
Use **Analisar cenários** para criar o relatório. A primeira análise concluída
fica associada à avaliação. Para analisar com outra versão do modelo ou com
índices atualizados, crie uma nova avaliação.

A API adiciona `scenario_report` e `scenario_reviews` à tabela de avaliações
na inicialização. O serviço usa os índices publicados de requisitos e casos
de teste do projeto configurado. Mantenha o plano de testes, a organização e
o projeto alinhados com a avaliação. Um ticket de outro projeto exige o plano
correspondente. Para registros antigos sem projeto, vale o projeto configurado.

## Como interpretar

O agente propõe até seis comportamentos e referencia um trecho numerado do
ticket para cada um. Confira se a condição e o resultado esperado estão
corretos antes de revisar. Cada comportamento recebe uma busca independente.
A busca híbrida combina vetores e BM25 com fusão por posição recíproca. Ela
reutiliza o conteúdo do Chroma e não exige reindexação. O limite padrão é de
dez requisitos e três testes por cenário.

O glossário opcional acrescenta termos à consulta por sigla e projeto.
O exemplo abaixo usa uma expansão ilustrativa.

```dotenv
SCENARIO_GLOSSARIES='{"RUMO":{"TMDS":"Train Management and Dispatch System"}}'
```

As análises convencionais do ticket mantêm o fluxo anterior. A nova aba
consulta vínculos do Azure DevOps em leitura entre o ticket e os candidatos
recuperados. Relações genéricas não comprovam que um teste verifica um requisito.
A análise mostra separadamente vínculos de teste formais e pares sugeridos
por coincidência de cobertura do cenário. Confirme se os dois artefatos tratam
da mesma condição, em especial nas coberturas parciais. Uma falha de acesso
deixa os vínculos desconhecidos.

O diagnóstico aponta onde investigar. Não estabelece causa raiz, execução
ou aprovação do teste. Itens fora dos candidatos não entram no cruzamento.

## Revisão humana e benchmark

Em **Revisar classificação**, informe separadamente o resultado esperado de
requisitos e testes, os IDs aplicáveis e a justificativa. A revisão é
compartilhada por avaliação e cenário. Editá-la substitui a referência
anterior, mantendo a conclusão original da IA. A resposta não treina o modelo.

O **Benchmark do projeto** agrupa avaliações por modelo, embeddings e versão
dos prompts. Respostas humanas inconclusivas ficam fora da classificação e da
recuperação. Uma classificação inconclusiva da IA diante de uma referência
conclusiva conta como desacerto.

- Acerto mede a proporção de classificações iguais à referência.
- Recuperação mede quantos IDs indicados foram recuperados sobre o total
  de IDs indicados. Sem IDs de referência, a métrica fica indisponível.
- Falsas ausências contam previsões de ausência em cenários cobertos, mesmo
  parcialmente. Coberturas totais indevidas contam previsões de cobertura
  total diante de uma referência parcial ou ausente.
- O tempo médio inclui a recuperação e as análises do cenário. Exclui a
  decomposição inicial e a busca de vínculos.

Para ver o histórico e comparar as buscas vetorial e híbrida nos mesmos
cenários revisados, use o ambiente Python da aplicação em `ticket-triage`.

```powershell
python -m scripts.scenario_benchmark
python -m scripts.scenario_benchmark --replay --limit 20
```

A segunda execução usa os índices atuais e o modelo configurado, sem gravar
novas avaliações. Ela repete a análise dos comportamentos salvos e não mede
a qualidade da decomposição. Pode gerar custos quando o modelo é remoto.
Mantenha os índices e as revisões estáveis durante a comparação. O histórico
pode conter amostras diferentes entre versões. Atualize `PROMPT_VERSION`
ao modificar as instruções dos agentes envolvidos.
