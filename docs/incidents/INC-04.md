# INC-04: custo triplicado sem nenhum erro

## Reprodução

Com o atalho `ask` do [INC-01](INC-01.md) e o ambiente limpo:

```
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## O que foi observado

As duas respostas estão certas e vieram do modelo. O problema só aparece no registro do provider:

| Chamada `answer` | `input_tokens` | `cached_tokens` | `cost_usd` | `duration_ms` |
|---|---|---|---|---|
| primeira | 1.657 | 0 | 0,0044925 | 1.314 |
| segunda | 1.643 | 0 | 0,0045175 | 1.368 |

As duas entradas têm em comum o manual do assistente, que é quase todo o prompt, e a segunda chamada não aproveitou nada.

## Causa

O cache do provider compara a entrada a partir do primeiro caractere. Em `app/assistant/prompt.py`, `system_prompt()` começa com `Data e hora atual: ...`, com microssegundos, seguido do manual. O início muda a cada chamada, e tudo o que vem depois deixa de ser prefixo comum.

A data bate com o relato: o `app/CHANGELOG.md` registra em 12/08 que a data e a hora passaram a ir "no início das instruções do modelo", e o custo por dia subiu de US$ 1,59 para US$ 5,43 em 12/08.

## Correção

O system prompt passou a ser só o manual. A data e a hora vão na mensagem do usuário. Decisão no [ADR 0003](../adr/0003-manter-o-inicio-do-prompt-fixo.md).

## Itens da suíte

`inc04-prefixo-reaproveitado`. A data e a hora no que o modelo recebe são conferidas em `development` pelo item `dev-mensagens-com-data-e-hora`.
