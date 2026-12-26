# Glossário técnico

Em **Glossário**, escolha **Extrair até 5 termos com IA**. A extração lê os
índices publicados para o projeto atual e envia somente amostras ao modelo
configurado. Use o modelo local para manter o processamento na máquina.
O processo consulta requisitos, testes, defeitos e as coleções de PDF
associadas ao projeto por `GLOSSARY_PDF_COLLECTIONS`.

A varredura procura siglas recorrentes. O agente seleciona termos e expressões
técnicas presentes nos exemplos e propõe definições, sinônimos, traduções,
categoria e termos relacionados. A aplicação confere o nome completo nos
trechos e prioriza expansões explícitas em listas de siglas dos PDFs.
Ocorrências são contagens nos trechos indexados e podem incluir sobreposições.
A confiança declarada pelo modelo não garante correção.

Após sincronizar as fontes, execute a extração novamente. A leitura dos índices
é completa, mas os termos já analisados usam uma assinatura de evidências para
evitar novas definições sem mudança. O processamento é sob demanda. A aplicação
não inicia uma extração em cada sincronização. Termos pendentes de revisão,
rejeitados ou obsoletos ficam fora da atualização automática. Para refazer uma
proposta específica, abra o termo e use **Reanalisar fontes**.

## Publicação

1. Abra **Revisar termo** e confira as fontes e exemplos.
2. Ajuste o nome completo, a definição, os equivalentes e a referência.
3. Escolha **Salvar proposta** para manter a edição pendente ou **Aprovar**
   e **Confirmar publicação** para usar a versão nas próximas análises.

O escopo global vale dentro da organização do Azure DevOps. Uma publicação
do projeto prevalece sobre a global com o mesmo termo. A extração cria
propostas de projeto. Use o cadastro ou a importação para criar termos globais.

Durante a revisão, a versão publicada continua em uso. Rejeitar uma revisão
mantém essa versão. Marcar um termo como obsoleto encerra seu uso e permite
que uma definição global aplicável volte a valer. Em caso de edição concorrente,
feche e reabra o termo para conferir a versão atual.

Para importar propostas, use uma lista JSON de até 200 itens. Por exemplo,

```json
[
  {
    "term": "ABC",
    "scope": "project",
    "draft": {
      "full_name": "Nome documentado",
      "definition": "Descrição validável do conceito",
      "category": "Sistema",
      "aliases": [],
      "translations": [],
      "related": [],
      "reference": "Manual do projeto, seção 2"
    }
  }
]
```

A importação é atômica. Um nome repetido dentro do mesmo escopo cancela o lote.

## Uso e avaliação

Até oito termos relevantes entram no contexto dos agentes. A busca considera
o nome, a sigla, os sinônimos e as traduções. Termos relacionados fornecem
contexto e não são tratados como equivalentes. A publicação não reescreve
avaliações históricas e não requer reindexação. A configuração legada
`SCENARIO_GLOSSARIES` permanece independente das propostas do glossário.

Em `ticket-triage`, use `python -m scripts.scenario_benchmark --replay --limit 20`
para comparar as buscas vetorial e híbrida nos mesmos cenários revisados.
Havendo termos publicados, o comando também compara expansão pelo glossário
e expansão com contexto dos agentes. Ele usa o modelo configurado e pode
gerar custos. O histórico separa as versões do vocabulário publicado pelo
identificador anexado à versão do prompt.
