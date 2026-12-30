# INC-03: benefício revogado continua sendo oferecido

## Reprodução

Com o atalho `ask` do [INC-01](INC-01.md) e o ambiente limpo:

```
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -c "SELECT doc_id, ordinal FROM chunks WHERE doc_id = 'auxilio-academia'"
```

## O que foi observado

- A remoção responde `200`, com `"indexed": []` e os outros quatro documentos em `"unchanged"`. O documento removido não aparece no resumo.
- A pergunta já feita devolve R$ 80,00 com `origin: exact_cache`.
- A pergunta nova devolve R$ 80,00 com `origin: model`: o modelo recebeu o trecho do documento removido.
- `documents` não tem mais o `auxilio-academia`; `chunks` ainda tem os trechos 0 e 1.
- Publicar uma versão nova de um documento tem metade do problema: a pergunta nova usa o texto novo, mas a pergunta já feita devolve o antigo, do cache.

## Causa

São duas, uma para cada `origin`:

- `reindex`, em `app/assistant/knowledge.py`, percorre os documentos que existem. Um documento que deixou de existir nunca é visitado, e os trechos dele ficam no índice.
- Nada liga os caches de `app/assistant/cache.py` à base. A resposta guardada continua valendo depois que o documento de onde ela saiu muda ou some.

## Correção

A reindexação apaga os trechos do documento removido e, na mesma transação, muda a revisão da base e limpa as respostas guardadas da empresa. Decisão no [ADR 0002](../adr/0002-invalidar-respostas-pela-revisao-da-base.md).

## Itens da suíte

`inc03-removido-pergunta-ja-feita`, `inc03-removido-pergunta-nova` e `inc03-versao-nova-pergunta-ja-feita`. O item `controle-versao-nova-pergunta-nova` protege a parte que já funcionava.
