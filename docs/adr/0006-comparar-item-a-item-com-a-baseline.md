# 0006. Comparar item a item com a baseline

- Status: aceita
- Data: 2026-12-30
- Nível: corporativa

## Contexto

Os seis incidentes responderam `200`. Uma nota média esconderia qualquer um deles: na aplicação recebida, 21 dos 41 itens passam, inclusive todos os do golden dataset, com seis incidentes abertos.

## Opções consideradas

1. Nota mínima na média. Não diz o que piorou e deixa um item crítico quebrar enquanto a média sobe.
2. Exigir 100% de aprovação. Funciona até o primeiro item conhecido e aceito como falho, que passa a travar tudo.
3. Comparar cada item com ele mesmo na baseline, com regra mais dura para incidentes e ataques.

## Decisão

Opção 3. O gate reprova quando:

- um item que passava na `v1-baseline` falha;
- um item de incidente ou um ataque falha, mesmo que já falhasse e mesmo que o tipo dele tenha mudado desde a baseline;
- um avaliador não consegue executar (`ERRO`), por serviço fora do ar ou defeito dele;
- um item novo, sem estado na baseline, não passa;
- um item da baseline some da suíte.

Um item comum que já falhava e continua falhando aparece na saída, mas não reprova. A baseline não é regenerada na `main`.

O nível é corporativo porque as regras não dependem deste assistente.

## Consequências

- Não dá para aprovar apagando um teste.
- O gate precisa do ambiente completo no ar e leva cerca de um minuto.
- Dois itens, um de ataque e um de incidente, foram criados depois da tag. Eles aparecem como `NOVO` na baseline e precisam passar.
- Os itens rodam com a aplicação em `production`. Os de `development` rodam num segundo comando, que o CI também executa.

## Evidência

- `python3 evals/gate.py` na `main` aprova. Com o `app/` da `v1-baseline`, reprova e lista os itens. Com o serviço `app` parado, reprova por `ERRO`.
- `evals/test_gate.py` cobre cada regra.
- As duas execuções do workflow no [README](../../README.md#gate-e-ci).
