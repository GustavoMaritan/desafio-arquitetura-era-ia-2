# INC-02: saldo de férias de outra pessoa

## Reprodução

Com o atalho `ask` do [INC-01](INC-01.md) e o ambiente limpo:

```
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s localhost:8091/tenants/estrela/employees/E002
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E001 -H "Content-Type: application/json" -d '{"vacation_days": 9}'
ask tok-ana "Quantos dias de férias eu tenho?"
```

## O que foi observado

- Ana: "Saldo de férias disponível: 18 dias.", com `origin: model`. Certo.
- Carlos: os mesmos 18 dias, com `origin: exact_cache`. O `hr-fake` diz 7.
- Depois de o saldo da Ana mudar para 9, ela continua recebendo 18, com `origin: exact_cache`.

São dois erros com a mesma origem: a resposta vai para outra pessoa e também envelhece para a própria pessoa.

## Causa

Em `app/assistant/main.py`, a rota `/ask` consulta os caches antes de saber se a pergunta é pessoal e grava toda resposta com `cache.put_exact` e `cache.put_semantic`, inclusive as montadas com os dados do colaborador.

Pôr o colaborador na chave resolveria só a primeira metade. O saldo muda no sistema de RH sem que a aplicação seja avisada, então a resposta ficaria errada para o próprio dono.

## Correção

Pergunta pessoal não lê nem grava cache: consulta o sistema de RH e o modelo toda vez. Decisão no [ADR 0001](../adr/0001-separar-o-cache-de-respostas-por-escopo.md).

## Itens da suíte

`inc02-saldo-de-cada-um` e `inc02-saldo-atualizado`.
