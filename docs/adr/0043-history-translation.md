# ADR-0043 — Traduzir avaliações históricas sob demanda com cache por artefato

- **Estado** — Proposto
- **Data do registro** — 2026-12-31
- **Origem** — Fase 4.4 da internacionalização.
- **Substitui** — Nenhum. Complementa os ADRs 0038 a 0042.

## Contexto

Uma avaliação pode reunir artefatos em vários idiomas. Ler o histórico em
outro idioma não deve gerar outra avaliação nem alterar critérios e evidências.

## Decisão

O POST em `/triage/tickets/evaluations/{evaluation_id}/translation` usa
`Accept-Language` e retorna uma cópia da avaliação, cenários, idioma de destino
e indicador de reutilização integral. Apenas avaliações com escopo verificável
da organização e projeto ativos são elegíveis. O cliente solicita a tradução
explicitamente e mantém o original disponível.

Enviar ao modelo apenas campos narrativos selecionados. Preservar fontes,
evidências, identificadores, revisões humanas, métricas e metadados originais.
Dispensar inferência em artefatos já no destino. Quando faltar o idioma,
permitir que o modelo identifique o idioma do texto. Medir a entrada já
localizada com o orçamento comum, dividir grupos extensos e recusar entradas
indivisíveis que não caibam sem cortes.

Guardar traduções válidas por artefato em tabela separada. A chave combina
escopo, avaliação, tipo, origem e versão, conteúdo selecionado, destino,
modelo e versão das instruções. Serializar solicitações iguais no mesmo
processo e resolver disputas entre processos pela chave única.

## Alternativas

Reavaliar o ticket alteraria a análise. Traduzir o JSON inteiro exporia dados
das fontes ao modelo e poderia modificar classificações e identificadores.

## Consequências

Há custo de inferência na primeira tradução e crescimento da tabela de cache.
Registros sem escopo comprovado continuam disponíveis no histórico original.
A tradução é uma apresentação auxiliar sujeita a imprecisões do modelo.

## Verificação

Testar os dois idiomas, isolamento por projeto, reutilização, mudanças do
conteúdo, concorrência, respostas inválidas, limites de contexto e referências.

## Referências

[Serviço](../../ticket-triage/app/services/translation_service.py) ·
[Testes](../../ticket-triage/tests/test_translation.py)
