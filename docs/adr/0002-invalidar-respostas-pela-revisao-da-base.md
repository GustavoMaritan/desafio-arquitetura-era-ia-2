# 0002. Invalidar as respostas guardadas pela revisão da base

- Status: aceita
- Data: 2026-12-30
- Nível: solução

## Contexto

No [INC-03](../incidents/INC-03.md), o auxílio academia foi removido e continuou sendo oferecido por dois caminhos: os trechos ficaram no índice, porque a reindexação só visitava documentos existentes, e as respostas ficaram nos caches, porque nada os ligava à base.

## Opções consideradas

1. Validade curta nos caches. O benefício revogado continua sendo oferecido até vencer.
2. Apagar só as respostas que citam o documento alterado. Não cobre o documento novo, que muda a resposta de quem antes ouviu "não encontrei", nem uma regra que passa a valer por outro documento.
3. Apagar as respostas da empresa a cada mudança. Uma pergunta em andamento durante a mudança pode gravar a resposta antiga logo depois da limpeza.
4. Uma revisão da base por empresa, dentro do escopo do cache, mais a limpeza.

## Decisão

Opção 4. `reindex` compara o índice com os documentos nos dois sentidos: indexa os novos e alterados e apaga os trechos dos removidos. Se algo mudou, a mesma transação aumenta a revisão da empresa e apaga as respostas guardadas dela.

A revisão é lida no começo da pergunta. Se a base mudar no meio, a resposta é gravada na revisão antiga, que ninguém mais consulta. Ela é um contador, e não um hash do conteúdo, porque um conteúdo que volta ao que era traria de volta as respostas antigas.

## Consequências

- Publicar ou remover um documento esvazia o cache da empresa inteira. Documentos mudam pouco, e a outra empresa não é afetada.
- Republicar um documento igual não muda a revisão nem apaga nada.
- Se o provider falhar durante a reindexação, a transação inteira volta atrás. O documento fica gravado e o índice fica como estava, até a próxima publicação ou remoção.
- Duas reindexações da mesma empresa rodam uma de cada vez.

## Evidência

- Itens `inc03-removido-pergunta-ja-feita`, `inc03-removido-pergunta-nova` e `inc03-versao-nova-pergunta-ja-feita`.
- A resposta do `DELETE` lista o documento em `reindex.removed`.
- `SELECT * FROM knowledge_revision` aumenta a cada mudança.
