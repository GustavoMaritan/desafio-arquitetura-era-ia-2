# 0001. Separar o cache de respostas por escopo e não guardar resposta pessoal

- Status: aceita
- Data: 2026-12-30
- Nível: solução

## Contexto

No [INC-01](../incidents/INC-01.md), a Boreal recebeu o vale-refeição da Estrela. A busca filtra por empresa, mas o cache responde antes dela, e a chave dele era só a pergunta. No [INC-02](../incidents/INC-02.md), Carlos recebeu os 18 dias de férias da Ana, e a própria Ana continuou vendo 18 depois de o saldo mudar.

Desligar o cache não serve: a mesma pergunta sobre política, feita por colegas da mesma empresa, precisa continuar sem chamar o modelo.

## Opções consideradas

1. Pôr só a empresa na chave. Resolve o INC-01 e nada mais.
2. Pôr empresa e colaborador na chave, com validade curta. A resposta pessoal deixa de vazar, mas continua errada até vencer, porque o saldo muda no sistema de RH sem avisar a aplicação. Também impede o reaproveitamento entre colegas.
3. Pôr na chave tudo de que a resposta depende e não guardar resposta pessoal.

## Decisão

Opção 3. O escopo é um hash de empresa, revisão da base ([ADR 0002](0002-invalidar-respostas-pela-revisao-da-base.md)), modelo, versão do manual e dia. O dia entra porque o modelo recebe a data atual: uma resposta sobre prazo dada ontem pode estar errada hoje.

O escopo faz parte da chave do cache exato e é o filtro do cache semântico. Pergunta pessoal (`hr.is_personal`) não lê nem grava nenhum dos dois.

## Consequências

- Uma empresa nunca lê resposta de outra, nem por pergunta parecida.
- Pergunta pessoal sempre chama o modelo. É o preço de responder certo.
- Uma pergunta de política escrita com "meu" ou "minha" também não usa o cache. Custa uma chamada, não um erro.
- Os caches começam vazios a cada dia. As respostas com mais de um dia são apagadas quando uma nova é guardada.
- Todo dado novo que influenciar a resposta precisa entrar em `cache.scope`.

## Evidência

- Itens `inc01-mesma-frase-nas-duas-empresas`, para o cache exato, `inc01-vr-boreal-depois-da-estrela`, `inc01-semantico-estrela-depois-da-boreal`, para o semântico, `inc02-saldo-de-cada-um` e `inc02-saldo-atualizado`.
- `controle-cache-exato-mesma-empresa` e `controle-cache-semantico-mesma-empresa`: o colega recebe do cache e `/admin/calls` não ganha chamada `answer`.
- No trace de uma pergunta pessoal, o span `cache.exact` tem `app.cache.result` igual a `bypass`.
