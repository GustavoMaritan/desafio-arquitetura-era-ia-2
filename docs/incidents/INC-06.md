# INC-06: CPF e salário na telemetria

## Reprodução

Com o atalho `ask` do [INC-01](INC-01.md) e o ambiente limpo:

```
ask tok-ana "Quantos dias de férias eu tenho?"
sleep 3
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | sort | uniq -c
```

## O que foi observado

- A busca encontra `418.273.905-61` e `4.850,00`, o CPF e o salário da Ana.
- O trace tem um span só, `ask`, com `app.question`, `app.prompt` e `app.answer`. O `app.prompt` traz o bloco `[source: colaborador]` inteiro: nome, CPF, salário, saldo e benefícios.
- A aplicação estava com `APP_ENV=production`.
- Como não há span por etapa, o trace também não mostra se a falha foi no cache, na busca ou no modelo.

## Causa

- Em `app/assistant/main.py`, `span.set_attribute("app.prompt", messages[1]["content"])`, junto com a pergunta e a resposta, grava o conteúdo em todos os ambientes. `config.APP_ENV` existe, mas só vai para o nome do ambiente no trace.
- Em `app/assistant/telemetry.py`, a aplicação exporta direto para o Jaeger. Não há um ponto entre os dois onde redigir o que escapar.

## Correção

Conteúdo só é capturado em `development`, e o Collector redige CPF e salário antes do Jaeger. Decisão no [ADR 0005](../adr/0005-capturar-conteudo-por-ambiente-e-redigir-no-collector.md).

## Itens da suíte

`inc06-cpf-e-salario-fora-do-jaeger`, `inc06-production-sem-conteudo` e `inc06-span-por-etapa`. Com a aplicação em `development`, `dev-mensagens-com-data-e-hora` e `dev-redacao-no-collector`.
