# 0003. Manter o início do prompt fixo

- Status: aceita
- Data: 2026-12-30
- Nível: software

## Contexto

No [INC-04](../incidents/INC-04.md), o custo por dia passou de US$ 1,59 para US$ 5,43 em 12/08, quando a data e a hora passaram a abrir o system prompt. O cache do provider compara a entrada desde o primeiro caractere. Com a hora no início, em microssegundos, nenhuma chamada tinha prefixo em comum com a anterior.

A data e a hora precisam continuar em toda chamada.

## Opções consideradas

1. Arredondar a hora para o dia e mantê-la no início. O modelo deixa de receber a hora, e uma mudança no manual continua dependendo da ordem.
2. Pôr a data no fim do system prompt.
3. Pôr a data na mensagem do usuário, depois da pergunta.

## Decisão

Opção 3. O system prompt é o manual, idêntico em toda chamada. O que muda vai para a mensagem do usuário: pergunta, data e hora, empresa e contexto. A regra é uma só: fixo antes, variável depois.

A opção 2 também funcionaria hoje, mas deixaria um valor variável dentro do bloco que precisa ser fixo.

## Consequências

- Nada variável pode entrar em `MANUAL`. O item da suíte reprova se entrar.
- Mudar o manual custa uma chamada sem cache e troca o escopo do cache de respostas ([ADR 0001](0001-separar-o-cache-de-respostas-por-escopo.md)).

## Evidência

- Item `inc04-prefixo-reaproveitado`, que exige `cached_tokens` de pelo menos 1.024 na segunda chamada.
- Item `dev-mensagens-com-data-e-hora`, em `development`: a mensagem enviada traz a data e a hora atuais.
- Medido em `/admin/calls`, com perguntas da Boreal:

| | `input_tokens` | `cached_tokens` | `cost_usd` | `duration_ms` |
|---|---|---|---|---|
| Antes, segunda chamada | 1.643 | 0 | 0,0045175 | 1.368 |
| Depois, primeira chamada | 1.642 | 0 | 0,0044750 | 1.328 |
| Depois, chamadas seguintes | 1.624 a 1.633 | 1.408 | 0,0011220 a 0,0012445 | 619 a 722 |
