# ADR-0028 — Contagem de tokens compatível com o modelo de IA

- **Estado** — Aceito
- **Data do registro** — 2026-12-29
- **Origem** — Etapa 3.11.1 de gerenciamento de contexto.
- **Substitui** — Nenhum. Complementa o [ADR-0013](0013-context-budget.md).

## Contexto

Tickets extensos e vários candidatos podem ultrapassar a janela do Ollama e provocar HTTP 400. Reservar espaço para instruções e respostas é necessário. Comparar o tamanho em bytes com o orçamento em tokens pode descartar evidências do RAG e causar avaliações inconclusivas mesmo com espaço disponível. A tokenização varia entre modelos e provedores.

## Decisão

Usar a contagem textual do LangChain. Injetar em ChatOllama a função custom_get_token_ids pela fábrica chat_model(). Carregar o artefato local da biblioteca tokenizers por nome do modelo e verificar seu SHA-256. Preservar a contagem nativa de ChatOpenAI quando a codificação for conhecida. No agente de requisitos, usar bytes UTF-8 com aviso explícito quando a contagem estiver indisponível.

Manter a margem para instruções, template e resposta, a redução progressiva de orçamento e a proteção contra falsos gaps do ADR-0013. A instalação do artefato é explícita e separada da inferência.

## Alternativas

Usar sempre bytes limita evidências. Aumentar num_ctx consome memória e mantém a imprecisão. Adicionar transformers somente para a contagem padrão do LangChain ainda usaria GPT-2 no ChatOllama instalado. Uma TokenizerInterface própria duplicaria o contrato disponível para esta tarefa.

## Consequências

A contagem local pode preservar mais candidatos sem ampliar a janela. O cache consome memória por processo. A implantação precisa incluir os arquivos e validar a associação ao trocar de modelo. O hash verifica integridade, mas não comprova equivalência ao tokenizador do servidor. A contagem textual não inclui todo o template de conversa. Atualizações do LangChain exigem revalidar o ponto de injeção.

## Verificação

Comparar IDs e contagem com o artefato local. Verificar uma carga por configuração em chamadas sequenciais, fallback sem GPT-2 e redução após HTTP 400. No CM 788417 conferir preservação dos dez candidatos e do cenário completo. Comparar o tamanho estimado com prompt_eval_count do Ollama e verificar se a diferença cabe na margem.

## Referências

- [Fábrica](../../ticket-triage/app/services/agent/chat.py)
- [Instalação e validação](../../ticket-triage/docs/tokenization.md)
- [Testes](../../ticket-triage/tests/test_tokenization.py)
