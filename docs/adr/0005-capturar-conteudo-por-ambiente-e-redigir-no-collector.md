# 0005. Capturar conteúdo por ambiente e redigir no Collector

- Status: aceita
- Data: 2026-12-30
- Nível: corporativa

## Contexto

No [INC-06](../incidents/INC-06.md), CPF e salário estavam nos traces de produção, abertos a toda a engenharia. A aplicação gravava pergunta, prompt e resposta em qualquer ambiente e exportava direto para o Jaeger. O suporte precisa ver o que o assistente recebeu; o DPO precisa que dado pessoal não se espalhe.

## Opções consideradas

1. Não capturar conteúdo em lugar nenhum. Atende o DPO e deixa o suporte sem ferramenta.
2. Redigir só na aplicação. Um atributo novo, gravado por descuido, vai direto para o Jaeger.
3. Capturar sempre e confiar só na redação do Collector. Em produção, o nome da pessoa e a pergunta dela continuariam no trace.
4. A aplicação decide o que captura, por ambiente, e o Collector redige tudo o que passa.

## Decisão

Opção 4.

- `config.CAPTURE_CONTENT` é a única chave, e só `APP_ENV=development` a liga. Um valor desconhecido não captura. Todo conteúdo passa por `telemetry.capture`.
- A aplicação exporta para o `otel-collector`, e só ele exporta para o Jaeger. Em `otel/collector.yaml`, CPF, o número que segue "salário" e valores a partir de mil reais (`4.850,00`, `4.850` ou `4850,00`) são trocados por uma marca, nos atributos, nomes e status dos spans e nos eventos.
- Se uma regra de redação falhar, o lote é descartado (`error_mode: propagate`).
- De uma exceção vai só o tipo, porque a mensagem pode carregar conteúdo.

O nível é corporativo porque a regra vale para qualquer sistema da Vereda que trate dado de colaborador.

## Consequências

- Investigar o conteúdo de uma reclamação exige reproduzir a pergunta em `development`.
- Valores a partir de mil reais também somem quando são de benefício. Perder um valor no trace é aceitável; deixar passar um salário, não.
- O nome do colaborador e o saldo de férias aparecem em `development`. Esse ambiente não deve receber dado real.
- Atributos em lista não são redigidos pelas regras atuais. A aplicação só grava em lista os ids de documentos.
- As regras do Collector ficam em um grupo por contexto. Numa lista só, ele aplica todas apenas aos eventos e deixa os spans passarem, sem erro. Foi assim na primeira versão, e quem acusou foi o item `dev-redacao-no-collector`.

## Evidência

- Itens `inc06-cpf-e-salario-fora-do-jaeger`, `inc06-production-sem-conteudo` e `inc06-span-por-etapa`, em `production`.
- Itens `dev-mensagens-com-data-e-hora` e `dev-redacao-no-collector`, em `development`. O segundo exige que a marca `[CPF]` apareça, para não passar só porque nada foi capturado.
