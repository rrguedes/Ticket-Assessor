# Tokenização da cobertura de requisitos

Execute a partir de `ticket-triage` com o ambiente do projeto ativo.

```powershell
python -m scripts.install_qwen_tokenizer
```

O instalador baixa apenas [tokenizer.json do Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/tokenizer.json), verifica o SHA-256 e valida a leitura antes de publicar o arquivo. Uma segunda execução reaproveita o arquivo verificado. Os pesos do modelo permanecem no Ollama.

O artefato local é ignorado pelo Git. Para Docker, execute o instalador antes de construir a imagem, pois o Dockerfile copia a pasta app. Para uso offline, copie o arquivo previamente verificado para o caminho configurado ou monte o diretório em /app/app/tokenizers. Reinicie a API após mudanças na configuração.

## Configuração

O mapeamento padrão é equivalente a esta variável de ambiente. Se definir LOCAL_TOKENIZERS, inclua todos os modelos locais desejados.

```dotenv
LOCAL_TOKENIZERS={"qwen3.5:4b":{"path":"app/tokenizers/qwen3.5-4b.json","sha256":"5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"}}
```

Use a chave exata de LOCAL_MODEL_NAME. Valide cada associação comparando a estimativa com o prompt_eval_count do Ollama em textos representativos. A biblioteca tokenizers desativa preenchimento, truncamento automático e adição de tokens especiais durante a contagem. A margem de 8.192 tokens cobre instruções, formatação e geração. O agente aplica o orçamento de 24.576 ao cenário e aos requisitos serializados. As tentativas seguintes reduzem esse orçamento quando o provedor rejeita o contexto.

Arquivo ausente, inválido ou com hash divergente aciona estimativa por bytes UTF-8 com aviso. O agente usa a contagem nativa para modelos OpenAI reconhecidos pelo tiktoken, que pode precisar obter o vocabulário na primeira execução. A configuração local não baixa arquivos durante a avaliação.

## Resumo e propostas

O resumo do ticket e os agentes de geração e revisão de requisitos e testes usam o [orçamento compartilhado](../../docs/adr/0033-proposal-context.md) quando o modelo informa uma janela de contexto. Com o Ollama configurado para 32.768 tokens, o limite de 24.576 inclui o texto do sistema e a mensagem final, inclusive o JSON, o glossário, as propostas e as instruções de correção quando presentes. Imagens não entram nessa contagem.

Se a entrada exceder o limite, o agente procura blocos repetitivos nos campos originais e mede novamente a mensagem serializada após a [compactação de logs](../../docs/adr/0032-log-compaction.md). O registro de diagnóstico informa a medida original, a final e o limite, em tokens ou em bytes quando o tokenizador estiver indisponível. O ticket salvo permanece intacto.

Se ainda faltar espaço, a API informa o limite de contexto antes da inferência. As rotas de propostas devolvem HTTP 422. Confira primeiro a disponibilidade do tokenizador e o tamanho das evidências. Aumentar a janela do Ollama exige memória adicional.

## Controle nas demais inferências

O [ADR-0036](../../docs/adr/0036-agent-context.md) estende o orçamento à avaliação de qualidade, aos resumos e comparações de defeitos, às comparações de testes, à auditoria de produção e ao glossário. A cobertura de requisitos compartilha a reserva e mantém sua seleção de candidatos. As mensagens de correção também entram na contagem.

Se o modelo não informar a janela, a aplicação usa 32.768 tokens como referência. O provedor pode ter uma janela menor. A reserva é de pelo menos 8.192 tokens e aumenta quando a geração configurada excede 4.096 tokens.

Na auditoria de produção, a descrição numerada precisa caber inteira para preservar possíveis negações. Se exceder o limite, o sinal é incerto e requer revisão manual. As comparações de defeitos e testes que não couberem permanecem pendentes para reprocessamento. O glossário preserva os trechos completos e interrompe a inferência excessiva.

## Regressão

Nas avaliações 87 e 89 do CM 788417, o teste com o glossário local preservou o cenário e dez candidatos em vez de sete. A entrada textual completa foi estimada em 8.057 tokens e o Ollama registrou 8.072. O resultado depende do modelo, do template e dos dados. O histórico salvo permanece intacto.

Consulte o [ADR-0028](../../docs/adr/0028-model-aware-tokenization.md).
