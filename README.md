# Ticket Assessor

O Ticket Assessor avalia tickets do Azure DevOps e ajuda a identificar lacunas de requisitos e testes. Informe o ID de um ticket para ver a nota, as evidências e as pendências. Para acompanhar um projeto ao longo do tempo, use os lotes e os relatórios.

[Configuração](#configuração-comum) · [Com Docker](#com-docker) · [Sem Docker](#sem-docker) · [Primeiro uso](#primeiro-uso) · [Operação](#operação)

## Funcionalidades

| Recurso | O que permite fazer |
| --- | --- |
| Avaliação individual | Acompanhar a análise em tempo real, conferir a composição da nota, consultar o histórico e comparar o ticket com defeitos semelhantes. A análise de imagens no resumo é opcional. |
| [Base de conhecimento](ticket-triage/docs/knowledge.md) | Sincronizar requisitos, casos de teste, defeitos e documentos de modos de operação. Acompanhar tarefas e agendar atualizações. |
| [Cobertura de requisitos](ticket-triage/docs/requirement-coverage.md) | Percorrer a hierarquia de vários produtos, incluindo suítes aninhadas, e comparar o cenário com requisitos funcionais e de segurança. |
| [Cenários e rastreabilidade](ticket-triage/docs/scenarios.md) | Revisar cenários, conferir vínculos com requisitos e testes e avaliar sugestões para preencher lacunas. |
| [Glossário](ticket-triage/docs/glossary.md) | Revisar termos descobertos pela IA e publicar definições para reutilização no projeto. |
| [Lotes](ticket-triage/docs/batches.md) | Selecionar tickets por filtros ou IDs, processar em segundo plano, acompanhar o progresso e retomar o trabalho pendente. |
| [Relatórios](ticket-triage/docs/reports.md) | Consultar tendências, matriz de cobertura e lacunas por projeto, período ou lote. Exportar em Excel e CSV. |

A auditoria de escapes para produção compara o campo **Exists in Production Build** com evidências da descrição. No RUMO, permite revisar divergências e acompanhar CBL, TWC e IVOC por período de criação do ticket. Um ticket pode aparecer em vários modos. Use o total de tickets únicos para evitar dupla contagem. A revisão fica na aplicação e preserva o registro original no Azure DevOps.

A API FastAPI serve a interface React e executa tarefas em segundo plano. O PostgreSQL guarda o histórico e o estado das tarefas. A busca de evidências combina índices locais no Chroma com manifestos e retratos das fontes. Consulte o [catálogo de decisões arquiteturais](docs/adr/README.md).

## Idioma

Use o seletor da interface React para alternar entre português do Brasil e inglês dos Estados Unidos. A escolha fica salva neste navegador em `ta.language`. No primeiro acesso, o sistema usa o primeiro idioma compatível do navegador ou adota português se nenhum for compatível.

A troca atualiza rótulos e formatos de datas e números sem iniciar outra avaliação. Novas análises e propostas usam o idioma selecionado ao iniciar a operação. Tickets do Azure DevOps, evidências, citações e comentários permanecem no idioma original.

O lote mantém o idioma escolhido na criação, inclusive ao retomar ou repetir itens com falha. O histórico mostra o idioma solicitado para o veredito. Registros antigos sem essa informação aparecem com idioma não registrado. Lotes antigos sem preferência são executados em português.

Análises incrementais podem combinar um veredito anterior e novas verificações em outro idioma. Para gerar uma avaliação inteira em inglês, selecione inglês e execute uma análise completa. A versão anterior continua no histórico.

Ao abrir uma avaliação, consulte o idioma solicitado e a versão de geração em cada seção. Por exemplo, um veredito gerado em português pode ter uma proposta de testes criada depois em inglês. A troca do idioma da interface preserva os dois textos. Se uma seção antiga não registrou esses dados, o sistema mantém a origem desconhecida.

Na API, `artifacts` reúne os metadados de `quality`, `requirements`, `test_cases` e `existing_defects`. Relatórios de cenários e propostas revisadas têm seu próprio campo `artifact`. O par `language` e `version` identifica a preferência solicitada e a versão da lógica de geração. A reutilização preserva esses valores. Consulte o [ADR-0042](docs/adr/0042-artifact-language.md).

A interface envia `Accept-Language` também no streaming e nas exportações. Clientes da API podem enviar `Accept-Language: en-US` ou `Accept-Language: pt-BR` e consultar `Content-Language` na resposta. Os cabeçalhos de CSV e Excel seguem o idioma escolhido. Para integrações, use as chaves estáveis dos relatórios JSON.

### Tradução do histórico

Abra uma avaliação no histórico, escolha o idioma de destino no seletor da interface e solicite a tradução. É possível voltar ao original. Trocar o idioma da interface por si só não envia o texto ao modelo.

A tradução usa os resultados gravados. Ela preserva a nota, os identificadores, as citações e o ticket original. Para conferir uma decisão técnica, consulte também o texto de origem. Se a tradução falhar, a avaliação continua disponível.

Clientes da API podem usar `POST /triage/tickets/evaluations/{evaluation_id}/translation` sem corpo, com `Accept-Language: en-US` ou `Accept-Language: pt-BR`. Use o ID da avaliação, que identifica uma versão do histórico, e não o número do ticket no Azure DevOps.

As traduções ficam no banco da aplicação. Proteja o cache e seus backups com os mesmos controles de acesso usados para o histórico. Consulte o [ADR-0043](docs/adr/0043-history-translation.md).

## Implantação

### Configuração comum

Os exemplos usam PowerShell, o projeto RUMO e modelos locais. Comece na raiz do repositório. Crie ou ajuste `ticket-triage/.env` em UTF-8. Use um PAT com leitura dos itens de trabalho e dos planos de teste nos projetos consultados. Substitua os valores de exemplo e mantenha o arquivo fora do Git.

```dotenv
AZURE_DEVOPS_ORG_URL=https://dev.azure.com/SUA_ORGANIZACAO
AZURE_DEVOPS_PROJECT=RUMO
AZURE_DEVOPS_PAT=SUBSTITUA_PELO_PAT
DATABASE_URL=postgresql://triage:SUA_SENHA@127.0.0.1:5432/ticket_triage
USE_LOCAL_MODELS=true
LOCAL_MODELS_BASE_URL=http://127.0.0.1:11434
LOCAL_MODEL_NAME=qwen3.5:4b
OPENAI_API_KEY=
EMBEDDING_MODEL=embeddinggemma-2:740m
CHROMA_PERSIST_DIRECTORY=chroma_db
TEST_CASE_INDEX=app/vector_store/test_cases/plan_536901.json
TEST_CASE_MANIFEST=app/vector_store/test_cases/manifest.json
REQUIREMENT_SOURCES=app/requirement_sources.json
AZURE_DEVOPS_DEFECT_PROJECTS=RUMO
SUMMARY_IMAGES_ENABLED=false
```

- Mantenha `OPENAI_API_KEY` presente mesmo vazia no modo local. Para usar OpenAI na geração, defina `USE_LOCAL_MODELS=false`, `OPENAI_MODEL` e a chave. As buscas vetoriais ainda dependem do Ollama.
- Para outro projeto, revise [as fontes de requisitos](ticket-triage/app/requirement_sources.json), o plano e as suítes, os caminhos `DEFECT_AREA_PATH` e `DEFECT_ITERATION_PATH` e os mapas `PRODUCTION_FIELDS`, `PRODUCTION_MODES` e `PRODUCTION_TYPES`. Os padrões em [config.py](ticket-triage/app/config.py) incluem valores específicos do RUMO. Separe os arquivos de índice de cada implantação.
- O [tokenizador do Qwen](ticket-triage/docs/tokenization.md) melhora a estimativa de espaço disponível para evidências na cobertura de requisitos. O instalador valida o SHA-256. Sem um tokenizador local compatível, a aplicação usa uma estimativa conservadora por bytes.

Escolha um dos dois procedimentos abaixo. Ambos terminam com a verificação em [Primeiro uso](#primeiro-uso).

### Com Docker

Use Docker com contêineres Linux e Compose com suporte a `!override` (2.24.4 ou superior). O [Dockerfile](ticket-triage/Dockerfile) compila o frontend e instala as dependências Python. Use uma cópia limpa do projeto para evitar que o build inclua dados locais de `app/vector_store`.

O [Compose do projeto](ticket-triage/docker-compose.yml) cria a aplicação e o PostgreSQL. Ele publica a porta 11434 na aplicação sem iniciar o Ollama. Para executar os três serviços juntos, crie **`ticket-triage/docker-compose.override.yml`** com o conteúdo abaixo. O Compose carrega esse arquivo automaticamente. O exemplo mantém o Ollama interno, publica a interface apenas na máquina local e usa um processo da API para os índices locais.

```yaml
services:
  app:
    ports: !override
      - "127.0.0.1:8000:8000"
    command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
    environment:
      LOCAL_MODELS_BASE_URL: http://ollama:11434
    volumes:
      - chroma_data:/app/chroma_db
      - knowledge_data:/app/app/vector_store
      - tokenizer_data:/app/app/tokenizers
  ollama:
    image: ollama/ollama
    restart: unless-stopped
    volumes:
      - ollama_data:/root/.ollama
volumes:
  chroma_data:
  knowledge_data:
  tokenizer_data:
  ollama_data:
```

Em `ticket-triage/`, forneça `POSTGRES_PASSWORD` na sessão antes de executar o Compose. Use uma senha forte com caracteres seguros para URL, por exemplo uma sequência hexadecimal aleatória. Guarde-a em um gerenciador de segredos e reutilize-a a cada implantação. O Compose monta `DATABASE_URL` com essa senha e o host `db`, substituindo o valor do arquivo `.env`. Alterar a variável depois da inicialização não troca a senha no banco existente.

```powershell
Set-Location ticket-triage
$env:POSTGRES_PASSWORD = Read-Host "Senha do PostgreSQL" -MaskInput
docker compose config --quiet
docker compose build app
docker compose up -d db ollama
docker compose exec ollama ollama pull qwen3.5:4b
docker compose exec ollama ollama pull embeddinggemma-2:740m
docker compose exec ollama ollama list
```

O parâmetro `-MaskInput` requer PowerShell 7.1 ou superior. Em Bash, use `read -rs POSTGRES_PASSWORD` e `export POSTGRES_PASSWORD`. Aguarde o Ollama iniciar antes dos downloads.

Prepare os volumes novos para o usuário da aplicação. Monte os scripts apenas durante a instalação do tokenizador, pois a imagem final contém apenas a aplicação e a interface.

```powershell
docker compose run --rm --no-deps --user root app chown appuser /app/chroma_db /app/app/vector_store /app/app/tokenizers
docker compose run --rm --no-deps -v ./scripts:/app/scripts:ro app python -m scripts.install_qwen_tokenizer
docker compose up -d
docker compose ps
docker compose logs --tail 100 app
```

### Sem Docker

Instale Python 3.11, uv, PostgreSQL 15 com `psql`, Node.js 22.12 ou superior, pnpm 10.32.1 e Ollama compatível com os modelos escolhidos. Inicie o PostgreSQL e o Ollama. Se o Ollama não estiver rodando como serviço, execute `ollama serve` em outro terminal.

**1. Crie o banco na primeira instalação.** Entre com `psql -h 127.0.0.1 -U postgres` e execute no console do PostgreSQL.

```sql
CREATE ROLE triage LOGIN;
\password triage
CREATE DATABASE ticket_triage OWNER triage;
\q
```

Atualize `DATABASE_URL` no arquivo `.env` com a senha definida. Codifique os caracteres reservados da senha para uso em URL.

**2. Prepare os modelos e a aplicação.** Execute a partir da raiz do repositório.

```powershell
ollama pull qwen3.5:4b
ollama pull embeddinggemma-2:740m
ollama list
uv sync --locked --python 3.11
.\.venv\Scripts\Activate.ps1
Set-Location ticket-triage
python -m scripts.install_qwen_tokenizer
Set-Location frontend
pnpm install --frozen-lockfile
pnpm build
Set-Location ..
```

Em Linux ou macOS, ative o ambiente com `source .venv/bin/activate` e use `cd` para mudar de diretório.

**3. Inicie a aplicação** em `ticket-triage/` com o ambiente virtual ativo.

```powershell
python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

A API inicializa as tabelas e serve o frontend compilado. Para execução contínua, configure o gerenciador de serviços do sistema com o Python do ambiente virtual, esse comando, o diretório de trabalho `ticket-triage/` e reinício automático. Garanta acesso de escrita aos diretórios de dados.

## Primeiro uso

1. Abra [a verificação de saúde](http://127.0.0.1:8000/triage/healthz). Espere `status` igual a `ok` e o campo `quality_version`. Essa rota verifica a API. Valide o Azure DevOps e os modelos nos próximos passos.
2. Acesse [a aplicação](http://127.0.0.1:8000/) e avalie um ticket conhecido pelo ID, inicialmente sem consultas aos índices. Confira o resultado e o histórico.
3. Em **Base de conhecimento → Fontes e agendamento**, confira os produtos, o plano e as suítes. Salve as fontes desejadas. Para documentos, disponibilize os PDFs em `KNOWLEDGE_PDF_DIRECTORY` (padrão `app/vector_store`). Confira se os nomes normalizados correspondem às coleções em `GLOSSARY_PDF_COLLECTIONS`. Com Docker, substitua `arquivo.pdf` pelo nome real e use `docker compose cp ./arquivo.pdf app:/app/app/vector_store/`.
4. Execute a carga **Completa** das fontes habilitadas. Confira o histórico, as contagens e a data de publicação. Depois, use a carga **Incremental** para as fontes que a suportam.
5. Reavalie um ticket com cobertura conhecida e confira os links recuperados. Uma busca por similaridade pode trazer candidatos irrelevantes. Um resultado **Inconclusivo** exige revisão antes de registrar uma lacuna.

## Operação

- **Atualização** — faça backup do PostgreSQL, de `chroma_db` e de `app/vector_store` com as tarefas paradas. No Docker, preserve os volumes e execute `docker compose up -d --build`. Use `docker compose stop` para parar os serviços. `docker compose down -v` apaga os volumes. Sem Docker, repita a instalação das dependências e o build e reinicie a API.
- **Acesso** — para disponibilizar a aplicação a uma equipe, proteja a interface e a API com autenticação e HTTPS em um proxy reverso. Preserve o streaming das avaliações. Restrinja o acesso aos documentos, índices, backups e credenciais.
- **Diagnóstico** — se aparecer a interface antiga, confira `frontend/dist` e reinicie a API. Se o modelo falhar, confira a URL do Ollama e os nomes em `ollama list`. Após trocar o modelo de embeddings, reconstrua os índices. Para problemas de contexto, confira a [configuração do tokenizador](ticket-triage/docs/tokenization.md).
- **API** — consulte o [Swagger](http://127.0.0.1:8000/triage/docs) para os contratos de avaliação (`POST /triage/tickets/evaluate`), streaming (`POST /triage/tickets/evaluate/stream`), histórico, lotes e relatórios.

## Desenvolvimento e testes

Execute em `ticket-triage/` com o ambiente Python ativo e as dependências instaladas. O teste de navegador requer Chrome e o build do frontend.

```powershell
python -m pytest
Set-Location frontend
pnpm test
pnpm build
pnpm test:browser
```

Para desenvolvimento da interface, execute `pnpm dev` em `ticket-triage/frontend/` com a API ativa.

## Sincronização pela linha de comando

Os comandos abaixo usam a instalação sem Docker em `ticket-triage/`. Em contêineres, prefira a tela **Base de conhecimento**. Evite sincronizações simultâneas sobre os mesmos índices.

### Requisitos

```powershell
python -m scripts.sync_requirements --project rumo --mode full
python -m scripts.sync_requirements --project rumo --mode incremental
```

Revise as remoções indicadas antes de confirmar a publicação conforme o [guia de cobertura](ticket-triage/docs/requirement-coverage.md).

### Sincronização dos casos de teste

A partir de `ticket-triage/`, execute `python -m scripts.tps` para baixar os casos das suítes **Non IVOC CBL** e **Non IVOC TWC**, incluindo suas subsuítes, do plano 536901. São usadas as mesmas configurações `AZURE_DEVOPS_ORG_URL`, `AZURE_DEVOPS_PROJECT` e `AZURE_DEVOPS_PAT` da aplicação. O PAT precisa ter acesso de leitura aos planos e work items.

Com a configuração de exemplo, o comando grava `app/vector_store/test_cases/plan_536901.json` com os campos originais dos work items, os produtos associados e a data da sincronização. Uma falha durante a coleta preserva o arquivo anterior. Execute novamente para atualizar o retrato completo. Após salvar o arquivo, o comando também reconstrói o índice de busca, que pode ser consultado pela interface ao habilitar a opção de casos de teste.

Cada caso também contém `normalized`, com texto legível para título, descrição, pré-condições e outros campos textuais disponíveis. Os passos são mantidos em ordem, com ação e resultado esperado separados; referências a passos compartilhados permanecem como referências e ainda não são expandidas. Os campos originais permanecem em `work_item.fields`, inclusive XML e HTML, para preservar os dados de origem. As próximas sincronizações geram essa representação automaticamente.


Para indexar o retrato já baixado, execute `python -m scripts.tci index` a partir de `ticket-triage/`. Consulte com `python -m scripts.tci search "descrição do cenário" -k 5`. A busca retorna os candidatos, seus metadados e a distância vetorial (quanto menor, mais próximo); isso não comprova cobertura. O Ollama e o modelo configurado em `EMBEDDING_MODEL` devem estar disponíveis, e `CHROMA_PERSIST_DIRECTORY` deve permanecer igual entre indexação e consulta.

A publicação do índice ocorre após a indexação completa. Se ela falhar, o JSON pode estar mais recente que o índice anterior, cuja data de sincronização é apresentada na busca. Cada reconstrução cria uma nova coleção; coleções anteriores permanecem no Chroma e podem ocupar espaço. Para validar a qualidade da busca, compare os resultados com casos conhecidos antes de usá-los na avaliação de cobertura.

Na interface, marque **Consultar Casos de Testes (Segmento)** para buscar os casos mais relevantes para o cenário do ticket. A avaliação informa a conclusão de cobertura da IA e apresenta os casos recuperados com links para o Azure DevOps. A similaridade da busca é apenas indicativa: revise pré-condições, passos e resultados esperados para confirmar a cobertura. O índice precisa estar criado antes da consulta; a localização do manifesto pode ser configurada em `TEST_CASE_MANIFEST` (padrão: `app/vector_store/test_cases/manifest.json`).

### Sincronização do índice de bugs/defects

Configure `AZURE_DEVOPS_DEFECT_PROJECTS=MRS,RUMO` e, se necessário, ajuste `DEFECT_AREA_PATH`, `DEFECT_ITERATION_PATH` e `DEFECT_START_DATE` (padrão: `2024-01-01`). O PAT precisa de acesso de leitura aos work items dos dois projetos.

Execute os comandos a partir de `ticket-triage/`, com o ambiente Python do projeto ativo.

| Comando | Uso |
| --- | --- |
| `python -m scripts.defects import` | Carrega o snapshot existente no PostgreSQL sem acessar o Azure ou gerar embeddings. |
| `python -m scripts.defects rebuild` | Reprocessa o snapshot no PostgreSQL e recria o índice local sem consultar o Azure. |
| `python -m scripts.defects full` | Busca todos os defeitos elegíveis desde a data configurada e reconcilia a base e o índice. Remove do cache dos projetos sincronizados os itens fora dos filtros. |
| `python -m scripts.defects incremental` | Para execução diária após a carga inicial. Busca itens novos e alterados desde o último marco e reconstrói o índice quando há mudanças. |

A avaliação busca o ID no PostgreSQL por organização e projeto. Se não o encontrar, consulta o Azure e guarda localmente os itens Bug e Defect. Os dados não expiram automaticamente. Atualize pela Base de conhecimento ou pelo script. Use `full` para reconciliar exclusões ou mudanças de filtros. O snapshot preserva os campos de origem e o cache guarda texto normalizado, incluindo comentários. Restrinja o acesso a ambos aos usuários autorizados do projeto.

O snapshot e o manifesto ficam em `app/vector_store/defects/`; seus caminhos podem ser configurados por `DEFECT_INDEX_SNAPSHOT` e `DEFECT_INDEX_MANIFEST`. Para consultar o índice manualmente, use `python -m scripts.defects search "descrição do defeito" -k 5`. O modelo de embeddings e o diretório Chroma devem ser os mesmos usados pela aplicação. Na avaliação, marque **Consultar bugs/defects existentes** para exibir os itens relacionados e a análise da IA.
