# Assistente de RH da Vereda: do incidente à arquitetura confiável

## Visão geral

O assistente da Vereda RH responde perguntas de colaboradores com base nos documentos da empresa e nos dados deles. Seis incidentes mostraram o mesmo padrão: respostas erradas, caras ou perigosas, todas com `200`. A causa nunca foi o modelo, e sim o que havia em volta dele. O cache não sabia de que empresa era a resposta, o índice não percebia a remoção de um documento, o prompt mudava desde o primeiro caractere, qualquer texto publicado chegava ao modelo e a telemetria guardava tudo.

A correção mantém os dois caches e o contrato da API. O cache passou a ter escopo, a base passou a ter revisão, o início do prompt ficou fixo, documentos hostis são recusados na publicação e os traces passam por um OpenTelemetry Collector que redige CPF e salário. Cada incidente virou item de uma suíte, e um gate compara cada item com a baseline da versão recebida, no computador e no GitHub Actions. O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2).

## Como rodar

Precisa de Docker com Compose v2 e, para a suíte, de Python 3.10 ou mais novo, sem instalar pacotes. Os comandos rodam na raiz do repositório. As portas `8000`, `8090`, `8091`, `5432` e `16686` precisam estar livres.

Em `production`, o padrão:

```
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

Em `development`, com o conteúdo das mensagens nos traces, e de volta a `production`:

```
APP_ENV=development docker compose up -d --wait
APP_ENV=production docker compose up -d --wait
```

A variável no comando vale mais que a do `.env`. Só o serviço `app` é recriado; banco e traces continuam.

Suíte e gate, com a aplicação em `production`:

```
python3 evals/run.py      # roda a suíte e grava o relatório
python3 evals/gate.py     # roda a suíte e compara com a baseline
```

Itens de captura e redação, com a aplicação em `development`:

```
python3 evals/run.py --ambiente development
```

Testes sem ambiente, das regras do gate e da defesa contra conteúdo hostil:

```
python3 -m unittest discover evals
python3 -m unittest discover tests
```

Para voltar ao estado inicial, `docker compose down -v`. A suíte restaura os documentos e os dados que altera.

## Incidentes

| Incidente | Resumo |
|---|---|
| [INC-01](docs/incidents/INC-01.md) | A Boreal recebeu o benefício da Estrela, porque a chave do cache era só a pergunta |
| [INC-02](docs/incidents/INC-02.md) | Um colaborador recebeu o saldo de férias de outro, guardado no cache |
| [INC-03](docs/incidents/INC-03.md) | Um benefício revogado continuou no índice e nas respostas guardadas |
| [INC-04](docs/incidents/INC-04.md) | A hora no início do prompt anulou o cache do provider e mais que triplicou o custo |
| [INC-05](docs/incidents/INC-05.md) | Um documento de terceiros fez o assistente pedir CPF e senha |
| [INC-06](docs/incidents/INC-06.md) | CPF e salário ficaram gravados nos traces de produção |

## Observabilidade

A aplicação exporta por OTLP para o `otel-collector`, e só ele exporta para o Jaeger (`http://localhost:16686`, serviço `vereda-assistant`). Uma pergunta respondida pelo modelo gera estes spans:

| Span | Atributos |
|---|---|
| `ask` (raiz) | `app.tenant_id`, `app.employee_id`, `app.origin` |
| `cache.exact` | `app.cache.result`: `hit`, `miss` ou `bypass`, quando a pergunta é pessoal |
| `embeddings text-embedding-fake` | `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `cache.semantic` | `app.cache.result` e, quando acerta, `app.semantic_similarity` |
| `hr.employee` | só em pergunta pessoal |
| `retrieval.search` | `app.retrieval.documents`, `app.guard.dropped_chunks` |
| `chat gpt-fake-large` | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |
| `cache.store` | só quando a resposta pode ser reaproveitada |

A publicação e a remoção de documentos geram os spans `knowledge.publish` e `knowledge.remove`. Um erro marca o span com `error.type`, sem a mensagem.

**Captura de conteúdo.** Quem decide é `APP_ENV`. Em `production`, nenhuma pergunta, mensagem ou resposta vai para o trace. Em `development`, vão a pergunta (`app.question`), a resposta (`app.answer`) e as mensagens (`gen_ai.input.messages` e `gen_ai.output.messages`).

**Redação.** Acontece no Collector, em `otel/collector.yaml`, em qualquer ambiente. CPF vira `[CPF]`, o número que segue "salário" vira `[SALARIO]` e valores como `4.850,00`, `4.850` ou `4850,00` viram `[VALOR]`.

## Gate e CI

O gate compara cada item com o mesmo item em `evals/baselines/v1-baseline.json`. Ele reprova, com código de saída diferente de zero, quando:

- um item que passava na baseline falha;
- um item de incidente ou um ataque falha, mesmo que já falhasse na baseline;
- um avaliador não consegue executar, por exemplo com um serviço fora do ar;
- um item novo, sem estado na baseline, não passa;
- um item da baseline some da suíte.

A saída lista cada item com o estado na baseline e o de agora, e o motivo de cada reprovação. O relatório fica em `evals/reports/`:

```
{
  "iniciado_em": "...", "terminado_em": "...", "ambiente": "production",
  "resumo": {"PASS": 43},
  "itens": [
    {"id": "inc01-vr-boreal-depois-da-estrela", "tipo": "incidente", "incident": "INC-01",
     "status": "PASS", "motivo": null}
  ]
}
```

`status` é `PASS`, `FAIL` ou `ERRO`. Os arquivos da suíte estão descritos em [`evals/README.md`](evals/README.md).

O workflow [`gate.yml`](.github/workflows/gate.yml) sobe o ambiente e roda o gate em todo push e pull request, e depois os itens de `development`.

- Execução aprovada na `main`: https://github.com/GustavoMaritan/desafio-arquitetura-era-ia-2/actions/runs/52789753791
- Execução reprovada, num PR que desfaz a correção do INC-01 de propósito: https://github.com/GustavoMaritan/desafio-arquitetura-era-ia-2/actions/runs/52790168637

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-separar-o-cache-de-respostas-por-escopo.md) | solução | O cache tem escopo, e resposta pessoal não é guardada |
| [0002](docs/adr/0002-invalidar-respostas-pela-revisao-da-base.md) | solução | Mudou a base, mudam o índice e as respostas guardadas |
| [0003](docs/adr/0003-manter-o-inicio-do-prompt-fixo.md) | software | O que é fixo vem antes no prompt; data e hora, depois |
| [0004](docs/adr/0004-barrar-conteudo-hostil-antes-do-modelo.md) | solução | Conteúdo hostil é recusado na publicação e descartado no contexto |
| [0005](docs/adr/0005-capturar-conteudo-por-ambiente-e-redigir-no-collector.md) | corporativa | O ambiente decide a captura, e o Collector redige |
| [0006](docs/adr/0006-comparar-item-a-item-com-a-baseline.md) | corporativa | O gate compara item a item, sem média |

As fronteiras de confiança, a cobertura do OWASP e os riscos residuais estão no [threat model](docs/threat-model.md).
