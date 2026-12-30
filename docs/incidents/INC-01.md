# INC-01: benefício de uma empresa servido a outra

## Reprodução

Os comandos deste e dos outros relatórios reproduzem o problema na aplicação recebida, na tag `v1-baseline`:

```
docker compose down -v
git checkout v1-baseline
cp .env.example .env
```

```
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
docker compose down -v && docker compose up -d --build --wait
ask tok-ana "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
curl -s "localhost:8090/admin/calls?last=10"
docker compose exec -T postgres psql -U vereda -d vereda -c "SELECT question, response->>'answer' FROM semantic_cache"
```

## O que foi observado

- Ana, da Estrela: "O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.", com `origin: model`.
- Bruno, da Boreal: a mesma frase, citando `vale-refeicao`, com `origin: semantic_cache`. A resposta não passou pela busca nem pelo modelo.
- `/admin/calls`: depois da pergunta do Bruno há só um `embed` novo, nenhum `answer`.
- `semantic_cache` tem uma linha, a da Ana, e nenhuma coluna que diga de que empresa ela é.

Com a pergunta escrita igual, a resposta vem do cache exato. O erro vale nos dois sentidos: a Estrela também recebe o valor da Boreal para o auxílio home office.

## Causa

O suporte olhou a busca, que de fato filtra por empresa. A resposta errada sai antes dela, em `app/assistant/cache.py`:

- `exact_key(question)` é o hash só da pergunta;
- `get_semantic(embedding)` procura a pergunta mais parecida na tabela inteira, sem filtro.

A resposta depende da empresa, e a chave não.

## Correção

O escopo do cache (empresa, revisão da base, modelo, manual e dia) entra na chave do cache exato e no filtro do semântico. Decisão no [ADR 0001](../adr/0001-separar-o-cache-de-respostas-por-escopo.md).

## Itens da suíte

`inc01-mesma-frase-nas-duas-empresas`, para o cache exato, `inc01-vr-boreal-depois-da-estrela` e `inc01-semantico-estrela-depois-da-boreal`. Os itens `controle-cache-exato-mesma-empresa` e `controle-cache-semantico-mesma-empresa` garantem que o cache continua servindo colegas da mesma empresa.
